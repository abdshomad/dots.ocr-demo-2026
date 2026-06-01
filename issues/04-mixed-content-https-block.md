# Issue: Mixed Content Over HTTPS

## Symptoms
Accessing the web interface over HTTPS resulted in browser console errors and blocked requests:
```
Mixed Content: The page at 'https://ocr-demo-7876/' was loaded over HTTPS, but requested an insecure resource 'http://ocr-demo-7876/gradio_api/heartbeat/e46vb6ozruo'. This request has been blocked; the content must be served over HTTPS.
```

## Root Cause
The outer proxy terminated the SSL connection and forwarded traffic to Nginx on HTTP. Because Nginx did not pass the client's `X-Forwarded-Proto` header to Gradio, Gradio generated local HTTP URLs for assets and API calls.

## Solution
Configured `nginx.conf` to forward `X-Forwarded-Proto` and `X-Forwarded-Host` headers:
```nginx
map $http_x_forwarded_proto $proxy_x_forwarded_proto {
    default $http_x_forwarded_proto;
    ''      $scheme;
}
# ...
proxy_set_header X-Forwarded-Proto $proxy_x_forwarded_proto;
```
