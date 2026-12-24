FROM postgres:16.6
COPY standby-entrypoint.sh /usr/local/bin/standby-entrypoint.sh
RUN chmod +x /usr/local/bin/standby-entrypoint.sh
ENTRYPOINT ["/usr/local/bin/standby-entrypoint.sh"]
CMD ["postgres"]
