# SSL Certificates

Place your TLS certificates here. **Never commit real certificates or private keys.**

## Files expected:

### Staging
- `staging.crt` — SSL certificate
- `staging.key` — SSL private key

### Production
- `production.crt` — SSL certificate
- `production.key` — SSL private key

## Generate self-signed certs for testing:

```bash
# Staging
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout staging.key -out staging.crt \
  -subj "/CN=staging.payrollsaas.com"

# Production (use Let's Encrypt or a real CA instead)
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout production.key -out production.crt \
  -subj "/CN=payrollsaas.com"
```
