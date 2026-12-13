import io
import uuid
from typing import Literal

import qrcode
from fastapi import APIRouter, Depends, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field
from qrcode.constants import ERROR_CORRECT_H
from sqlalchemy import Text, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from starlette.concurrency import run_in_threadpool

from app.auth import require_token
from app.config import settings
from app.db import get_session
from app.models import (
    CookSession,
    NotebookPage,
    PantryItem,
    Recipe,
    RecipeTag,
    RecipeVersion,
    Redirect,
    StepPhoto,
    Tag,
)
from app.routers.diners import as_table, load_diners
from app.routers.equipment import inventory
from app.schemas.diner import ConstraintIssueOut, VerdictOut, known_constraints
from app.schemas.equipment import CeilingOut, EquipmentCheckOut
from app.schemas.recipe import (
    CookSessionCreate,
    CookSessionOut,
    FormulaOut,
    PageRef,
    PanScaleRequest,
    PanScaleResponse,
    RecipeCard,
    RecipeCreate,
    RecipeFull,
    RecipeUpdate,
    ScaleRequest,
    ScaleResponse,
    VersionOut,
)
from app.services.constraints import evaluate_for_diners
from app.services.density import bakers_percent, grams_display, pan_factor, to_grams
from app.services.equipment import cross_contamination, missing_equipment, scale_ceiling
from app.services.images import ImageTooLarge, StoredImage, UnsupportedImage, store_image
from app.services.pantry import rank_recipes
from app.services.scaling import format_amount, scale_ingredients
from app.services.versions import (
    NoCurrentVersion,
    append_version,
    apply_recipe_fields,
    current_version,
)

router = APIRouter(prefix="/recipes", tags=["recipes"])

MAX_SCALE_FACTOR = 4


class ImportUrlRequest(BaseModel):
    url: str = Field(min_length=8, max_length=2000)


class ParsePassageRequest(BaseModel):
    """A library passage on its way into the notebook (the read loop closing)."""

    text: str = Field(min_length=20, max_length=20_000)
    #: The citation's book title and page — becomes the bare source line.
    source_title: str | None = Field(default=None, max_length=300)
    page: int | None = Field(default=None, ge=1)


class ParseTextRequest(BaseModel):
    """Recipe text the cook pasted in (from a chat, a message, a note)."""

    text: str = Field(min_length=20, max_length=20_000)


class TranslateRequest(BaseModel):
    """A recipe's words on the way to another language. Amounts and units are
    carried through untouched — see services/translate.py."""

    target: str = Field(default="en", pattern=r"^(en|fr|de|ro)$")
    title: str = ""
    meta: str | None = None
    ingredients: list[dict] = []
    steps: list[dict] = []
    notes: list[str] = []


async def _resolve(session: AsyncSession, slug: str, *, with_versions: bool = False) -> Recipe:
    """Fetch by slug, honouring the redirect table (renamed slugs keep working)."""
    q = select(Recipe).where(Recipe.slug == slug)
    if with_versions:
        q = q.options(selectinload(Recipe.versions))
    recipe = (await session.execute(q)).scalar_one_or_none()
    if recipe is None:
        target = (
            await session.execute(select(Redirect.slug).where(Redirect.old_slug == slug))
        ).scalar_one_or_none()
        if target:
            return await _resolve(session, target, with_versions=with_versions)
        raise HTTPException(404, f"No recipe with slug '{slug}'")
    return recipe


def _current_version(recipe: Recipe) -> RecipeVersion:
    try:
        return current_version(recipe)
    except NoCurrentVersion as exc:
        raise HTTPException(500, str(exc)) from exc


def _full(recipe: Recipe) -> RecipeFull:
    return RecipeFull(
        **RecipeCard.model_validate(recipe).model_dump(),
        source=recipe.source,
        cover_thumb_url=recipe.cover_thumb_url,
        pages=[PageRef.model_validate(p) for p in recipe.pages],
        current_version=VersionOut.model_validate(_current_version(recipe)),
    )


async def _resolve_tags(session: AsyncSession, names: list[str]) -> list[Tag]:
    """Get-or-create tags by name (case-insensitive dedupe, order preserved)."""
    cleaned: list[str] = []
    for name in names:
        name = name.strip()
        if name and name.lower() not in {c.lower() for c in cleaned}:
            cleaned.append(name)
    if not cleaned:
        return []
    existing = {
        t.name.lower(): t
        for t in (
            (await session.execute(select(Tag).where(func.lower(Tag.name).in_([c.lower() for c in cleaned]))))
            .scalars()
            .all()
        )
    }
    out: list[Tag] = []
    for name in cleaned:
        tag = existing.get(name.lower())
        if tag is None:
            tag = Tag(name=name)
            session.add(tag)
        out.append(tag)
    return out


async def _ranked_by_pantry(
    session: AsyncSession, recipes: list[Recipe], max_missing: int | None
) -> list[RecipeCard]:
    """Cards in "what can I make" order (services/pantry.py). The pantry is passed
    as the cook's own names so the service derives the same keys the pantry was
    stored under; reference cards are not meals and drop out, as the service decides.

    Each card also carries how much gear the kitchen lacks: "what can I make" is a
    question about the batterie as much as the pantry — the ingredients for a
    braise are no use without something to braise in. It does not reorder the list;
    the pantry decides that.
    """
    have = (await session.execute(select(PantryItem.name))).scalars().all()
    kit = await inventory(session)
    candidates = []
    for r in recipes:
        current = next((v for v in r.versions if v.is_current), None)
        if current is None:
            continue
        candidates.append(
            {"slug": r.slug, "title": r.title, "noscale": r.noscale,
             "ingredients": current.ingredients}
        )
    by_slug = {r.slug: r for r in recipes}
    out: list[RecipeCard] = []
    for row in rank_recipes(candidates, have, max_missing):
        recipe = by_slug[row["slug"]]
        card = RecipeCard.model_validate(recipe)
        card.missing = row["missing"]
        card.missing_names = row["missing_names"]
        current = next((v for v in recipe.versions if v.is_current), None)
        card.missing_equipment = len(missing_equipment(list(current.equipment or []), kit))
        out.append(card)
    return out


def _verdict(recipe: Recipe, version: RecipeVersion, table: list[dict]) -> VerdictOut:
    """The current version against everyone at the table (services/constraints.py)."""
    # Steps too: a dish that dredges the beef in flour is not gluten-free, and this
    # endpoint answered "ok" for a celiac on exactly that (CLAUDE.md §1).
    result = evaluate_for_diners(
        {"gf": recipe.gf, "ingredients": version.ingredients, "steps": version.steps}, table)
    return VerdictOut(
        verdict=result["verdict"],
        issues=[ConstraintIssueOut(**issue) for issue in result["issues"]],
    )


def _annotate_verdicts(cards: list[RecipeCard], recipes: list[Recipe], table: list[dict]) -> None:
    """Fill each card's verdict and issues. Reference cards are not meals and keep null."""
    by_slug = {r.slug: r for r in recipes}
    for card in cards:
        recipe = by_slug[card.slug]
        current = next((v for v in recipe.versions if v.is_current), None)
        # A reference *card* has no diners; a recipe that simply does not scale does.
        # This read `noscale`, so ticking "Doesn't scale" on a real dinner took it out
        # of the celiac column on the list — the same conflation `gf_audit.audit` had
        # (CLAUDE.md §1).
        if current is None or str(recipe.category or "").strip().lower() == "reference":
            continue
        verdict = _verdict(recipe, current, table)
        card.verdict = verdict.verdict
        card.issues = verdict.issues


@router.get("", response_model=list[RecipeCard])
async def list_recipes(
    category: str | None = None,
    q: str | None = None,
    ingredient: str | None = None,
    gf: bool | None = None,
    tag: str | None = None,
    status: str = "active",
    rank: Literal["pantry"] | None = None,
    max_missing: int | None = Query(default=None, ge=0),
    diners: str | None = None,
    session: AsyncSession = Depends(get_session),
):
    table = as_table(await load_diners(session, diners))
    query = select(Recipe).order_by(Recipe.category, Recipe.title)
    if rank is not None or table or status == "draft":
        query = query.options(selectinload(Recipe.versions))
    if status != "all":
        query = query.where(Recipe.status == status)
    if category:
        query = query.where(Recipe.category == category)
    if q:
        # "what can I make": titles, tag names, or current-version ingredients
        needle = f"%{q}%"
        current_ing = (
            select(RecipeVersion.recipe_id)
            .where(RecipeVersion.is_current, cast(RecipeVersion.ingredients, Text).ilike(needle))
            .scalar_subquery()
        )
        tagged = (
            select(RecipeTag.recipe_id)
            .join(Tag, Tag.id == RecipeTag.tag_id)
            .where(Tag.name.ilike(needle))
            .scalar_subquery()
        )
        query = query.where(
            Recipe.title.ilike(needle) | Recipe.id.in_(current_ing) | Recipe.id.in_(tagged)
        )
    if ingredient:
        query = query.where(
            Recipe.id.in_(
                select(RecipeVersion.recipe_id)
                .where(
                    RecipeVersion.is_current,
                    cast(RecipeVersion.ingredients, Text).ilike(f"%{ingredient}%"),
                )
                .scalar_subquery()
            )
        )
    if gf is not None:
        query = query.where(Recipe.gf == gf)
    if tag:
        query = (
            query.join(RecipeTag, RecipeTag.recipe_id == Recipe.id)
            .join(Tag, Tag.id == RecipeTag.tag_id)
            .where(func.lower(Tag.name) == tag.lower())
        )
    recipes = (await session.execute(query)).scalars().all()
    if rank == "pantry":
        cards = await _ranked_by_pantry(session, recipes, max_missing)
    else:
        cards = [RecipeCard.model_validate(r) for r in recipes]
    if table:
        _annotate_verdicts(cards, recipes, table)
    if status == "draft":
        from app.services.gf_audit import risks_for

        for card, recipe in zip(cards, recipes, strict=True):
            current = next((v for v in recipe.versions if v.is_current), None)
            card.gf_risks = len(risks_for(current.ingredients, current.steps)) if current else 0
    return cards


@router.get("/{slug}/constraints", response_model=VerdictOut)
async def recipe_constraints(
    slug: str,
    diners: str | None = None,
    constraints: str | None = None,
    session: AsyncSession = Depends(get_session),
):
    """Can these people eat this? Diners by id, or ad-hoc constraint names
    (`?constraints=celiac,vegan`), or both — the union is evaluated and each
    issue names the diners it concerns. Nothing to evaluate against is a 422,
    not an "ok": a green chip that meant "nobody asked" would be a lie.
    """
    recipe = await _resolve(session, slug, with_versions=True)
    # `category == "Reference"`, as the list and the audit decide it — not `noscale`,
    # which refused a dinner that does not double while the list flagged it `swap`.
    if is_reference(recipe.category):
        raise HTTPException(400, f"'{recipe.slug}' is a reference card, not a meal")
    table = as_table(await load_diners(session, diners))
    adhoc = [c for c in (constraints or "").split(",") if c.strip()]
    if adhoc:
        try:
            adhoc = known_constraints(adhoc)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        table.append({"name": "", "constraints": adhoc})
    if not table:
        raise HTTPException(422, "Name diners (?diners=) or constraints (?constraints=)")
    verdict = _verdict(recipe, _current_version(recipe), table)
    for issue in verdict.issues:
        issue.diners = [name for name in issue.diners if name]
    return verdict


@router.get("/{slug}", response_model=RecipeFull)
async def get_recipe(slug: str, session: AsyncSession = Depends(get_session)):
    recipe = await _resolve(session, slug, with_versions=True)
    return _full(recipe)


@router.get("/{slug}/versions", response_model=list[VersionOut])
async def list_versions(slug: str, session: AsyncSession = Depends(get_session)):
    """Full version history, oldest first — the order the iOS app relies on;
    the web switcher re-sorts newest-first client-side."""
    recipe = await _resolve(session, slug, with_versions=True)
    ordered = sorted(recipe.versions, key=lambda v: v.version)
    return [VersionOut.model_validate(v) for v in ordered]


@router.get("/{slug}/versions/{version}", response_model=VersionOut)
async def get_version(slug: str, version: int, session: AsyncSession = Depends(get_session)):
    """The full body of one past version.

    /versions returns metadata only, so until now an old version existed in the
    database but could not be read back — the append-only history was write-only,
    and the version switcher had nothing to switch to.
    """
    recipe = await _resolve(session, slug, with_versions=True)
    match = next((v for v in recipe.versions if v.version == version), None)
    if match is None:
        raise HTTPException(404, f"Recipe '{slug}' has no version {version}")
    return VersionOut.model_validate(match)


@router.post("/{slug}/versions/{version}/restore", response_model=RecipeFull,
             dependencies=[Depends(require_token)])
async def restore_version(slug: str, version: int, session: AsyncSession = Depends(get_session)):
    """Bring a past version back as a new current version.

    Append-only, like every other write: restoring v1 over v6 creates v7 with v1's
    contents. Nothing is destroyed, so a restore is itself undoable — which is the
    whole point of keeping the history.
    """
    recipe = await _resolve(session, slug, with_versions=True)
    source = next((v for v in recipe.versions if v.version == version), None)
    if source is None:
        raise HTTPException(404, f"Recipe '{slug}' has no version {version}")
    if source.is_current:
        return _full(recipe)

    # The body is read off `source` before append_version flips the flags — it
    # stays attached to the session while the collection is mutated underneath it.
    append_version(
        recipe,
        ingredients=source.ingredients,
        steps=source.steps,
        notes=source.notes,
        label=source.label or f"restored v{source.version}",
        # Restoring a body means restoring what it needed to be cooked. Omitted, this
        # defaulted to [] and the restored version lost its equipment — which is the
        # only input the celiac shared-gear check has (§1). Bringing back a recipe is
        # not the moment to quietly drop what it is cooked in.
        equipment=list(source.equipment or []),
    )
    await session.commit()
    await session.refresh(recipe, ["versions"])
    return _full(recipe)


@router.post("", response_model=RecipeFull, status_code=201, dependencies=[Depends(require_token)])
async def create_recipe(payload: RecipeCreate, session: AsyncSession = Depends(get_session)):
    exists = (
        await session.execute(select(func.count()).select_from(Recipe).where(Recipe.slug == payload.slug))
    ).scalar_one()
    if exists:
        raise HTTPException(409, f"Slug '{payload.slug}' already exists")
    _gf_gate(payload.status, payload.gf, payload.ingredients, payload.steps)
    recipe = Recipe(
        slug=payload.slug,
        title=payload.title,
        category=payload.category,
        meta=payload.meta,
        base_yield=payload.base_yield,
        yield_word=payload.yield_word,
        gf=payload.gf,
        noscale=payload.noscale,
        source=payload.source,
        private=payload.private,
        status=payload.status,
    )
    append_version(
        recipe,
        ingredients=[i.model_dump(exclude_none=True) for i in payload.ingredients],
        steps=[s.model_dump(exclude_none=True) for s in payload.steps],
        notes=payload.notes,
        label=payload.label,
        equipment=[e.model_dump(exclude_none=True) for e in payload.equipment],
    )
    recipe.tag_rows = await _resolve_tags(session, payload.tags)
    recipe.pages = [NotebookPage(page_number=p.page_number, section=p.section) for p in payload.pages]
    session.add(recipe)
    await session.commit()
    await session.refresh(recipe, ["versions", "tag_rows", "pages"])
    return _full(recipe)


@router.put("/{slug}", response_model=RecipeFull, dependencies=[Depends(require_token)])
async def update_recipe(slug: str, payload: RecipeUpdate, session: AsyncSession = Depends(get_session)):
    """Append-only: every PUT creates a new version and marks it current."""
    recipe = await _resolve(session, slug, with_versions=True)
    _gf_gate(payload.status or recipe.status, recipe.gf if payload.gf is None else payload.gf,
             payload.ingredients, payload.steps, was_live_gf=recipe.status == "active" and recipe.gf)
    apply_recipe_fields(recipe, payload)
    append_version(
        recipe,
        ingredients=[i.model_dump(exclude_none=True) for i in payload.ingredients],
        steps=[s.model_dump(exclude_none=True) for s in payload.steps],
        notes=payload.notes,
        label=payload.label,
        equipment=(
            [e.model_dump(exclude_none=True) for e in payload.equipment]
            if payload.equipment is not None
            else list(_current_version(recipe).equipment or [])
        ),
    )
    if payload.tags is not None:
        recipe.tag_rows = await _resolve_tags(session, payload.tags)
    if payload.pages is not None:
        recipe.pages = [
            NotebookPage(page_number=p.page_number, section=p.section) for p in payload.pages
        ]
    await session.commit()
    await session.refresh(recipe, ["versions", "tag_rows", "pages"])
    return _full(recipe)


def _gf_gate(status: str, gf: bool, ingredients, steps, *, was_live_gf: bool = False) -> None:
    """Nothing *becomes* live and tagged gluten-free while the audit flags a line.

    Becoming means: created as active, a draft or archived recipe going active, or the
    GF tag added to a live recipe — so no order of steps gets around it. A recipe that
    is already live and tagged edits freely (the owner's call, 2026-12-13): five seed
    recipes carry flagged lines today, and its warnings keep showing everywhere else.
    No override: write the line honestly ("gluten-free tamari") or untick GF. 422 rather
    than 409, which on a create already means the slug is taken (CLAUDE.md §1).
    """
    from app.services.gf_audit import risks_for

    if status != "active" or not gf or was_live_gf:
        return
    risks = risks_for(ingredients, steps)
    if risks:
        lines = "; ".join(f"{r['ingredient']} ({r['why']})" for r in risks)
        raise HTTPException(
            422,
            f"Tagged gluten-free, but the audit flags: {lines}. Write the line as gluten-free "
            "or untick GF before this goes live.",
        )


@router.post("/{slug}/scale", response_model=ScaleResponse)
async def scale_recipe(slug: str, payload: ScaleRequest, session: AsyncSession = Depends(get_session)):
    recipe = await _resolve(session, slug, with_versions=True)
    if recipe.noscale:
        raise HTTPException(400, f"'{recipe.slug}' is a reference card and does not scale")
    if payload.target_yield > recipe.base_yield * MAX_SCALE_FACTOR:
        raise HTTPException(400, f"Max scale is {MAX_SCALE_FACTOR}× base ({recipe.base_yield * MAX_SCALE_FACTOR})")
    version = _current_version(recipe)
    scaled = scale_ingredients(version.ingredients, recipe.base_yield, payload.target_yield)
    return ScaleResponse(
        slug=recipe.slug,
        base_yield=recipe.base_yield,
        target_yield=payload.target_yield,
        yield_word=recipe.yield_word,
        ingredients=_with_grams(scaled),
        ceiling=await _ceiling(session, version),
    )


async def _ceiling(session: AsyncSession, version: RecipeVersion) -> CeilingOut | None:
    """The scale ceiling for a version against the batterie, or None when the
    kitchen has nothing with a capacity to measure against."""
    kit = await inventory(session)
    if not kit:
        return None
    return CeilingOut(**scale_ceiling(version.ingredients, kit))


def _with_grams(rows: list[dict]) -> list[dict]:
    """Each scaled row with its weight (services/density.py); None where the table
    does not know the ingredient, so a client shows the volume it already has."""
    out: list[dict] = []
    for row in rows:
        amount = float(row["scaled_amount"])
        unit = str(row.get("unit") or "")
        name = str(row.get("name") or "")
        out.append(
            {
                **row,
                "grams": to_grams(amount, unit, name),
                "grams_display": grams_display(amount, unit, name),
            }
        )
    return out


@router.get("/{slug}/formula", response_model=FormulaOut)
async def recipe_formula(slug: str, session: AsyncSession = Depends(get_session)):
    """The current version as a baker's formula — every ingredient as a percentage
    of the flour, plus hydration. Null when the recipe is not one; a reference card
    is never one, whatever its ingredient list says."""
    recipe = await _resolve(session, slug, with_versions=True)
    if recipe.noscale:
        return FormulaOut(formula=None)
    version = _current_version(recipe)
    return FormulaOut(formula=bakers_percent(version.ingredients))


@router.get("/{slug}/ceiling", response_model=CeilingOut)
async def recipe_ceiling(slug: str, session: AsyncSession = Depends(get_session)):
    """How far this recipe scales before it outgrows the largest vessel in the
    batterie (services/equipment.scale_ceiling).

    Advisory, never enforced: `POST /scale` still honours a target the ceiling
    would refuse, because a cook who knows they will use two pots is right and the
    server is not there to argue. The clients clamp their steppers and name the
    limiting vessel.
    """
    recipe = await _resolve(session, slug, with_versions=True)
    version = _current_version(recipe)
    return CeilingOut(**scale_ceiling(version.ingredients, await inventory(session)))


@router.get("/{slug}/equipment-check", response_model=EquipmentCheckOut)
async def recipe_equipment_check(
    slug: str, diners: str | None = None, session: AsyncSession = Depends(get_session)
):
    """What the kitchen lacks for this recipe, and — only when someone at the table
    is celiac — which steps reach for gear that keeps gluten around.

    The cross-contamination list is empty for everyone else on purpose: it is a
    warning about a real risk to one person (CLAUDE.md §1), and shown to a table
    with no celiac at it, it would be noise that teaches cooks to ignore it.
    """
    recipe = await _resolve(session, slug, with_versions=True)
    version = _current_version(recipe)
    needs = list(version.equipment or [])
    kit = await inventory(session)
    table = as_table(await load_diners(session, diners))
    celiac = any("celiac" in (d.get("constraints") or []) for d in table)
    return EquipmentCheckOut(
        missing=missing_equipment(needs, kit),
        cross_contamination=cross_contamination(needs, kit) if celiac else [],
    )


@router.post("/{slug}/pan-scale", response_model=PanScaleResponse)
async def pan_scale_recipe(
    slug: str, payload: PanScaleRequest, session: AsyncSession = Depends(get_session)
):
    """Move the current version between tins: every amount × the ratio of the pan
    areas. A thin loop in the router — the arithmetic is services/density.pan_factor
    and services/scaling.format_amount, both fixture-pinned."""
    recipe = await _resolve(session, slug, with_versions=True)
    if recipe.noscale:
        raise HTTPException(400, f"'{recipe.slug}' is a reference card and does not scale")
    version = _current_version(recipe)
    try:
        factor = pan_factor(
            payload.from_pan.model_dump(exclude_none=True),
            payload.to_pan.model_dump(exclude_none=True),
        )
    except KeyError as exc:
        raise HTTPException(422, f"A pan of that shape needs {exc.args[0]}") from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    rows: list[dict] = []
    for ing in version.ingredients:
        amount = float(ing.get("amount") or 0)
        unit = str(ing.get("unit") or "")
        scaled = amount * factor if amount else 0
        rows.append({**ing, "amount": scaled, "display": format_amount(scaled, unit)})
    return PanScaleResponse(factor=factor, ingredients=rows)


@router.post("/parse-photo", dependencies=[Depends(require_token)])
async def parse_photo_endpoint(photo: UploadFile):
    """Owner's notebook photo → structured draft for the editor (E2). Never
    auto-saves; never accepts library content. Cloud call is public-tier only."""
    from app.services.gf_audit import scan_ingredients, scan_steps
    from app.services.photo_import import parse_photo

    draft = await parse_photo(await photo.read(), photo.content_type or "")
    # The URL and passage importers both return `gf_risks` beside their draft; this one
    # returned a bare draft, so a photographed page was the one import a cook could
    # accept with no hidden-gluten warning at all (CLAUDE.md §1).
    body = draft.model_dump() if hasattr(draft, "model_dump") else dict(draft)
    body["gf_risks"] = _gf_risks(body.get("ingredients"), body.get("steps"))
    return body


def is_reference(category) -> bool:
    from app.services.gf_audit import is_reference as _is_reference

    return _is_reference(category)


def _gf_risks(ingredients, steps=None) -> list[dict]:
    """The rows and the method — see `gf_audit.risks_for`, which owns this."""
    from app.services.gf_audit import risks_for

    return risks_for(ingredients, steps)


@router.post("/translate", dependencies=[Depends(require_token)])
async def translate_endpoint(payload: TranslateRequest):
    """Translate a draft or recipe into another language, review-first like every
    other import: the caller shows the result and the cook decides."""
    from app.services.gf_audit import scan_ingredients, scan_steps
    from app.services.translate import translate_recipe

    body = payload.model_dump(exclude={"target"})
    # Scanned *before* the model runs, and returned beside the translation.
    #
    # `apply_lines` replaces every ingredient name with the model's words, so the audit
    # run afterwards reads the model's vocabulary, not the recipe's. "Sojasauce" coming
    # back as "umami sauce" or "dark sauce" removes the risk and nothing notices — a
    # model silently lowering a gluten warning, which is the one thing it must never do
    # (CLAUDE.md §1). The rules cannot un-paraphrase a name, so the risks that travel
    # with a translation are the ones found in the original, and the editor shows those.
    risks = _gf_risks(body.get("ingredients"), body.get("steps"))

    translated = await translate_recipe(body, payload.target)
    translated["gf_risks"] = risks
    return translated


@router.post("/import-url", dependencies=[Depends(require_token)])
async def import_url_endpoint(payload: "ImportUrlRequest"):
    """Recipe URL → structured draft for the editor (F4). Review-first —
    never auto-saved; source line = bare domain."""
    from app.services.import_url import import_from_url
    from app.services.llm import get_provider

    return await import_from_url(payload.url, get_provider())


@router.post("/parse-passage", dependencies=[Depends(require_token)])
async def parse_passage_endpoint(payload: ParsePassageRequest):
    """A library passage → structured draft for the editor — the library finally able
    to put a recipe *into* the notebook instead of only describing one.

    Same review-first rule as photo and URL import: nothing saves until the form is
    submitted. The draft is marked private (CLAUDE.md §1 — corpus content stays inside
    this deployment), which keeps it out of master.md and cards.pdf. Deterministic
    parsing first; a prose-shaped passage falls back to the local model, and the text
    never leaves the house either way.
    """
    from app.services.gf_audit import scan_ingredients, scan_steps
    from app.services.passage_import import passage_to_draft

    draft = await passage_to_draft(
        payload.text, fallback_title=(payload.source_title or "").split("—")[0].strip()
    )
    source = payload.source_title or "library"
    if payload.page:
        source += f" · p.{payload.page}"
    return {
        "draft": draft.model_dump(),
        "source": source,
        "private": True,
        "gf_risks": _gf_risks(draft.ingredients, draft.steps),
    }


@router.post("/parse-text", dependencies=[Depends(require_token)])
async def parse_text_endpoint(payload: ParseTextRequest):
    """Pasted recipe text → structured draft for the editor.

    The same engine as `parse-passage` and the same review-first rule: nothing saves
    until the cook saves it. The difference is the tier. Pasted text is the cook's own,
    not the copyrighted shelf, so the draft is not private and carries no source line.
    """
    from app.services.passage_import import passage_to_draft

    draft = await passage_to_draft(payload.text)
    return {
        "draft": draft.model_dump(),
        "source": None,
        "private": False,
        "gf_risks": _gf_risks(draft.ingredients, draft.steps),
    }


@router.get("/{slug}/sessions", response_model=list[CookSessionOut])
async def list_sessions(
    slug: str, limit: int = 10, session: AsyncSession = Depends(get_session)
):
    """Cook history, newest first — app-only, never exported. Each row carries the
    version it was cooked from, and the version it became if it was promoted."""
    recipe = await _resolve(session, slug)
    rows = (
        (
            await session.execute(
                select(CookSession)
                .where(CookSession.recipe_id == recipe.id)
                .order_by(CookSession.finished_at.desc())
                .limit(max(1, min(limit, 50)))
            )
        )
        .scalars()
        .all()
    )
    return [CookSessionOut.model_validate(r) for r in rows]


@router.post(
    "/{slug}/sessions",
    response_model=CookSessionOut,
    status_code=201,
    dependencies=[Depends(require_token)],
)
async def log_session(
    slug: str, payload: CookSessionCreate, session: AsyncSession = Depends(get_session)
):
    """Log a finished cook, stamped with the version that was on screen — so a
    note from last time is read against the words it was written about."""
    recipe = await _resolve(session, slug, with_versions=True)
    from app.models.recipe import utcnow

    finished = utcnow()
    row = CookSession(
        recipe_id=recipe.id,
        recipe_version_id=_current_version(recipe).id,
        started_at=payload.started_at or finished,
        finished_at=finished,
        scaled_yield=payload.scaled_yield,
        notes=(payload.notes or "").strip() or None,
    )
    session.add(row)
    await session.commit()
    return CookSessionOut.model_validate(row)


@router.post(
    "/{slug}/sessions/{session_id}/promote",
    response_model=RecipeFull,
    dependencies=[Depends(require_token)],
)
async def promote_session(
    slug: str, session_id: uuid.UUID, session: AsyncSession = Depends(get_session)
):
    """Turn what you wrote during a cook into the next version.

    The body of the current version is carried over unchanged and the cook's note
    is appended to its notes — the point is to keep the note, not to guess at the
    method it describes. Append-only like every other write (services/versions.py),
    so nothing is overwritten and the promotion is itself undoable by restoring.

    409 when the cook left no note, and when it has already been promoted: a second
    press would mint a version identical to the first but for the date in its label.
    """
    recipe = await _resolve(session, slug, with_versions=True)
    row = await session.get(CookSession, session_id)
    if row is None or row.recipe_id != recipe.id:
        raise HTTPException(404, f"Recipe '{slug}' has no cook session {session_id}")
    if row.promoted_version_id is not None:
        raise HTTPException(409, f"That cook is already version {row.promoted_version}")
    note = (row.notes or "").strip()
    if not note:
        raise HTTPException(409, "That cook has no notes to promote")

    current = _current_version(recipe)
    minted = append_version(
        recipe,
        ingredients=current.ingredients,
        steps=current.steps,
        notes=[*current.notes, note],
        label=f"from cook {row.finished_at:%Y-%m-%d}",
        # Same reason as restore: promoting a cook's note carries the body over
        # unchanged, and the gear it needs is part of that body.
        equipment=list(current.equipment or []),
    )
    # A new version has no photos: said out loud, so serialising it after the
    # flush below does not go looking for them with a lazy load.
    minted.step_photos = []
    await session.flush()
    row.promoted_version_id = minted.id
    await session.commit()
    await session.refresh(recipe, ["versions"])
    return _full(recipe)


# ------------------------------------------------------------------- photos
#
# A photo is metadata, not a version: setting or clearing one never appends a
# recipe_version. Storage is by content hash (services/images.py), so clearing
# leaves the file on disk — the same bytes sent again cost nothing and nothing
# else can be pointing at it that we would break. Photos never reach master.md
# or cards.pdf.


async def _stored_photo(photo: UploadFile) -> StoredImage:
    """Decode and store a multipart upload; 415 for anything Pillow cannot read,
    413 for more bytes than the limit. The Pillow work runs off the event loop."""
    data = await photo.read()
    try:
        return await run_in_threadpool(store_image, data, photo.content_type)
    except ImageTooLarge as exc:
        raise HTTPException(413, str(exc)) from None
    except UnsupportedImage as exc:
        raise HTTPException(415, str(exc)) from None


@router.post("/{slug}/cover", response_model=RecipeFull, dependencies=[Depends(require_token)])
async def set_cover(slug: str, photo: UploadFile, session: AsyncSession = Depends(get_session)):
    """Set the recipe's cover photo (multipart field `photo`)."""
    recipe = await _resolve(session, slug, with_versions=True)
    stored = await _stored_photo(photo)
    recipe.cover_path = stored.path
    await session.commit()
    return _full(recipe)


@router.delete("/{slug}/cover", status_code=204, dependencies=[Depends(require_token)])
async def clear_cover(slug: str, session: AsyncSession = Depends(get_session)):
    """Clear the cover. Idempotent; the file stays on the volume."""
    recipe = await _resolve(session, slug)
    recipe.cover_path = None
    await session.commit()
    return Response(status_code=204)


@router.post(
    "/{slug}/sessions/{session_id}/photo",
    response_model=CookSessionOut,
    dependencies=[Depends(require_token)],
)
async def set_session_photo(
    slug: str,
    session_id: uuid.UUID,
    photo: UploadFile,
    session: AsyncSession = Depends(get_session),
):
    """A photo of the finished dish on one cook (multipart field `photo`)."""
    recipe = await _resolve(session, slug)
    row = await session.get(CookSession, session_id)
    if row is None or row.recipe_id != recipe.id:
        raise HTTPException(404, f"Recipe '{slug}' has no cook session {session_id}")
    stored = await _stored_photo(photo)
    row.photo_path = stored.path
    await session.commit()
    return CookSessionOut.model_validate(row)


def _step_in_range(version: RecipeVersion, index: int) -> None:
    if not 0 <= index < len(version.steps or []):
        raise HTTPException(
            404, f"Version {version.version} has no step {index} (0…{len(version.steps or []) - 1})"
        )


@router.put(
    "/{slug}/steps/{index}/photo", response_model=RecipeFull, dependencies=[Depends(require_token)]
)
async def set_step_photo(
    slug: str, index: int, photo: UploadFile, session: AsyncSession = Depends(get_session)
):
    """Put a photo on step `index` (0-based) of the current version, replacing
    any it already has (multipart field `photo`). 404 past the last step."""
    recipe = await _resolve(session, slug, with_versions=True)
    current = _current_version(recipe)
    _step_in_range(current, index)
    stored = await _stored_photo(photo)
    existing = next((p for p in current.step_photos if p.step_index == index), None)
    if existing is not None:
        existing.path = stored.path
    else:
        current.step_photos.append(StepPhoto(step_index=index, path=stored.path))
    await session.commit()
    await session.refresh(recipe, ["versions"])
    return _full(recipe)


@router.delete(
    "/{slug}/steps/{index}/photo", status_code=204, dependencies=[Depends(require_token)]
)
async def clear_step_photo(slug: str, index: int, session: AsyncSession = Depends(get_session)):
    """Take the photo off step `index` of the current version. 404 past the last
    step; otherwise idempotent, and the file stays on the volume."""
    recipe = await _resolve(session, slug, with_versions=True)
    current = _current_version(recipe)
    _step_in_range(current, index)
    existing = next((p for p in current.step_photos if p.step_index == index), None)
    if existing is not None:
        current.step_photos.remove(existing)
        await session.commit()
    return Response(status_code=204)


def _annotation_out(a) -> dict:
    return {
        "step_index": a.step_index,
        "phrase": a.phrase,
        "title": a.title,
        "source_path": a.source_path,
        "heading": a.heading,
        "page": a.page,
        "snippet": a.snippet,
    }


@router.get("/{slug}/annotations")
async def list_annotations(slug: str, session: AsyncSession = Depends(get_session)):
    """Cached library margin notes for the current version (F5)."""
    from app.models import RecipeAnnotation

    recipe = await _resolve(session, slug, with_versions=True)
    current = _current_version(recipe)
    rows = (
        (
            await session.execute(
                select(RecipeAnnotation)
                .where(RecipeAnnotation.recipe_version_id == current.id)
                .order_by(RecipeAnnotation.step_index)
            )
        )
        .scalars()
        .all()
    )
    return {"annotated": bool(rows), "annotations": [_annotation_out(a) for a in rows]}


@router.post("/{slug}/annotate", dependencies=[Depends(require_token)])
async def annotate_recipe(
    slug: str, force: bool = False, session: AsyncSession = Depends(get_session)
):
    """Run retrieval over the current version's steps and cache the results.
    Skips work when the version is already annotated (unless force)."""
    from app.models import RecipeAnnotation
    from app.services.annotate import build_annotations

    recipe = await _resolve(session, slug, with_versions=True)
    current = _current_version(recipe)
    existing = (
        (
            await session.execute(
                select(RecipeAnnotation).where(RecipeAnnotation.recipe_version_id == current.id)
            )
        )
        .scalars()
        .all()
    )
    if existing and not force:
        return {"annotated": True, "annotations": [_annotation_out(a) for a in existing]}
    for row in existing:
        await session.delete(row)
    rows = await build_annotations(current.id, current.steps)
    session.add_all(rows)
    await session.commit()
    return {"annotated": bool(rows), "annotations": [_annotation_out(a) for a in rows]}


def _translation_out(row, version) -> dict:
    # The risks the *original* rows carry, beside the model's words — exactly what the
    # ad-hoc translate route returns, and this one did not. The rows themselves also
    # keep the flagged original name in their note (`translate.carry_risks`), so a
    # reader who never asks for `gf_risks` still meets "Sojasauce" beside its paraphrase.
    return {
        "lang": row.lang,
        "title": row.title,
        "meta": row.meta,
        "ingredients": row.ingredients,
        "steps": row.steps,
        "notes": row.notes,
        "gf_risks": _gf_risks(version.ingredients, version.steps),
    }


@router.get("/{slug}/translations/{lang}")
async def get_translation(
    slug: str, lang: str, session: AsyncSession = Depends(get_session)
):
    """A saved translation of the current version, if one has been made.

    Reading needs no token, like the recipe itself — the point is to open a
    recipe on a phone and read it.
    """
    from app.models import RecipeTranslation

    recipe = await _resolve(session, slug, with_versions=True)
    current = _current_version(recipe)
    row = (
        await session.execute(
            select(RecipeTranslation).where(
                RecipeTranslation.recipe_version_id == current.id,
                RecipeTranslation.lang == lang,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        return {"available": False, "lang": lang}
    return {"available": True, **_translation_out(row, current)}


@router.post("/{slug}/translations/{lang}", dependencies=[Depends(require_token)])
async def make_translation(
    slug: str,
    lang: str,
    force: bool = False,
    session: AsyncSession = Depends(get_session),
):
    """Translate the current version and keep it, so the next read is instant.

    The stored recipe is never touched: this is a reading aid beside the cook's
    own words, not a replacement for them.
    """
    from app.models import RecipeTranslation
    from app.services.translate import translate_recipe

    recipe = await _resolve(session, slug, with_versions=True)
    current = _current_version(recipe)
    existing = (
        await session.execute(
            select(RecipeTranslation).where(
                RecipeTranslation.recipe_version_id == current.id,
                RecipeTranslation.lang == lang,
            )
        )
    ).scalar_one_or_none()
    if existing is not None and not force:
        return {"available": True, **_translation_out(existing, current)}

    translated = await translate_recipe(
        {
            "title": recipe.title,
            "meta": recipe.meta,
            "ingredients": current.ingredients,
            "steps": current.steps,
            "notes": current.notes,
        },
        lang,
    )
    if existing is not None:
        await session.delete(existing)
        await session.flush()
    row = RecipeTranslation(
        recipe_version_id=current.id,
        lang=lang,
        title=translated["title"],
        meta=translated.get("meta"),
        ingredients=translated["ingredients"],
        steps=translated["steps"],
        notes=translated["notes"],
    )
    session.add(row)
    await session.commit()
    return {"available": True, **_translation_out(row, current)}


@router.get("/{slug}/qr")
async def recipe_qr(slug: str, session: AsyncSession = Depends(get_session)):
    recipe = await _resolve(session, slug)
    qr = qrcode.QRCode(error_correction=ERROR_CORRECT_H, box_size=8, border=2)
    qr.add_data(f"{settings.base_url.rstrip('/')}/r/{recipe.slug}")
    qr.make(fit=True)
    img = qr.make_image(fill_color="#14161C", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png")
