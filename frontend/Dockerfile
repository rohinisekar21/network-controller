# Stage 1: build the React app into static files.
FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

# Stage 2: serve the files with nginx and forward /api to the controller.
FROM nginx:alpine
# The official nginx image fills ${CONTROLLER_URL} into files under /etc/nginx/templates at start-up.
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
ENV CONTROLLER_URL=http://controller:8000
EXPOSE 80
