FROM nginx:1.27-alpine

RUN apk add --no-cache python3

WORKDIR /opt/admin_panel

COPY scripts/build_config.py /opt/admin_panel/scripts/build_config.py
COPY app/ /opt/admin_panel/app/
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY docker-entrypoint.sh /docker-entrypoint.d/40-build-runtime-config.sh

RUN chmod +x /docker-entrypoint.d/40-build-runtime-config.sh

EXPOSE 80
