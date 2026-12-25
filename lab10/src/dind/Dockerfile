FROM docker:27-dind
COPY certs/gitlab.local.crt /usr/local/share/ca-certificates/gitlab.local.crt
RUN update-ca-certificates \
 && mkdir -p /etc/docker/certs.d/gitlab.local:5050 /etc/docker/certs.d/gitlab.local \
 && cp /usr/local/share/ca-certificates/gitlab.local.crt /etc/docker/certs.d/gitlab.local:5050/ca.crt \
 && cp /usr/local/share/ca-certificates/gitlab.local.crt /etc/docker/certs.d/gitlab.local/ca.crt
