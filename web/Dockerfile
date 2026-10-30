# Built with the repo root as context (docker-compose.yml): the app imports
# shared/design (motion.json, type.json, tile.svg) by relative path from web/,
# so it has to sit beside /app exactly as it sits beside web/ in the checkout.
# The root .dockerignore keeps the context to web/ and shared/design.
FROM node:22-alpine AS build
WORKDIR /app
COPY web/package.json web/package-lock.json* ./
RUN npm install
COPY web/ .
COPY shared/design /shared/design
RUN npm run build

FROM node:22-alpine
WORKDIR /app
COPY --from=build /app/build ./build
COPY --from=build /app/package.json ./
COPY --from=build /app/node_modules ./node_modules
EXPOSE 3000
ENV PORT=3000
CMD ["node", "build"]
