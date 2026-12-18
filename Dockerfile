FROM docker.io/library/node:26-alpine@sha256:25b52ad77df41b7b108d3d08aa9ec25a82293c9a150f16498ed35c5e8eed1f0b AS dependencies

WORKDIR /usr/src/app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund

COPY server.js ./
COPY images/ ./images/
COPY public/ ./public/
COPY scripts/ ./scripts/

FROM docker.io/library/alpine:3@sha256:4982316723c1242097cdb63f1362899011d8f95168da8a619a774453b7d9e1c1
LABEL maintainer="Michael Büchner <m.buechner@dnb.de>"

WORKDIR /usr/src/app
RUN apk upgrade --no-cache \
    && apk add --no-cache libstdc++ libatomic \
    && addgroup -S appgroup \
    && adduser -S -G appgroup appuser \
    && chown appuser:appgroup .

COPY --from=dependencies /usr/local/bin/node /usr/local/bin/node
COPY --from=dependencies /usr/local/LICENSE /usr/local/share/doc/node/LICENSE
COPY --from=dependencies --chown=appuser:appgroup /usr/src/app/ ./

USER appuser
ENV NODE_ENV=production

RUN node --version

EXPOSE 8080

CMD ["node", "server.js"]
