<script lang="ts">
  import RecipeForm from '$lib/components/RecipeForm.svelte';

  /** Editing is the same form as adding, in `edit` mode: it PUTs a new version
   *  rather than POSTing a recipe, and carries the importers, the version label,
   *  the tags and the notebook pages. This page is the route, not a second editor. */
  let { data, form } = $props();
</script>

<svelte:head>
  <title>Edit {data.recipe.title} — The Sharp Edge</title>
</svelte:head>

<RecipeForm
  mode="edit"
  recipe={data.recipe}
  {form}
  photoImport={data.photoImport}
  eyebrow="Edit recipe"
  heading={data.recipe.title}
  submitLabel="Save new version"
  cancelHref="/r/{data.recipe.slug}"
/>
