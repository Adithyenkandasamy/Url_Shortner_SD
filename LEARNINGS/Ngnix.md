
# Ngnix
- Run the App as Three Instances
![alt text](image.png)

- Open File Commmand:
```sudo nano /etc/nginx/sites-available/urlshortener```
- Paste The Code:
```
 upstream urlshortener_backend {

    least_conn;

    server 127.0.0.1:8001 max_fails=3 fail_timeout=10s;
    server 127.0.0.1:8002 max_fails=3 fail_timeout=10s;
    server 127.0.0.1:8003 max_fails=3 fail_timeout=10s;

    keepalive 32;
}

server {

    listen 8080;

    server_name localhost;

    location / {

        proxy_pass http://urlshortener_backend;

        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

    }
}
```
- Explanation For the Things We Implemented:

| Configuration | Purpose |
|---|---|
| `upstream` | Defines backend application servers |
| `least_conn` | Selects the server with the fewest active connections |
| `max_fails` | Failure threshold for passive health checks |
| `fail_timeout` | Failure observation and temporary unavailability period |
| `proxy_pass` | Forwards requests to backend servers |
| `X-Forwarded-For` | Preserves the originating client IP chain |
| `keepalive` | Allows upstream connection reuse |

- Configuration To Enable:
-```sudo ln -s /etc/nginx/sites-available/urlshortener \
/etc/nginx/sites-enabled/```

- Test: ```sudo nginx -t```

- If Successful: `sudo systemctl reload nginx`
- Then yah the load Balancer Is installed Successfully