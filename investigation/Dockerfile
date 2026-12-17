# One site, one sign-in: the investigation prototype at /, the 3D twin as static files at /twin.
# Build context is the repository root (see render.yaml).
FROM node:20-slim AS twin
WORKDIR /twin
COPY twin/web/package.json twin/web/package-lock.json ./
RUN npm ci
COPY twin/web/ ./
RUN TWIN_EXPORT=1 npx next build

FROM python:3.12-slim
WORKDIR /app
COPY veritas/ /app/veritas/
RUN pip install --no-cache-dir /app/veritas
COPY investigation/ /app/investigation/
RUN pip install --no-cache-dir "/app/investigation[web]"
COPY twin/sim/sim/ /app/twin/sim/sim/
COPY --from=twin /twin/out /app/twin_static
ENV TWIN_STATIC_DIR=/app/twin_static TWIN_SIM_DIR=/app/twin/sim PORT=10000
EXPOSE 10000
CMD uvicorn qinv.web.app:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips "*"
