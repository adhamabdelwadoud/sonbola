FROM node:22-alpine AS build
WORKDIR /app
COPY frontend/package.json ./frontend/
RUN cd frontend && npm install --no-audit --no-fund
COPY frontend/ frontend/
COPY assets/ assets/
RUN cd frontend && npm run build

FROM nginx:alpine
COPY --from=build /app/frontend/dist /usr/share/nginx/html
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
