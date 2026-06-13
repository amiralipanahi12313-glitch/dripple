# Auth Service API

Base URL: /auth

## Endpoints

### POST /auth/register

Register a new user.

Request body:

{
    "username": "johndoe",
    "email": "john@example.com",
    "password": "StrongP@ssw0rd!"
}

Response (201):

{
    "access_token": "eyJhbGciOiJIUzI1NiIs...",
    "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
    "token_type": "bearer",
    "expires_in": 900,
    "user_id": 1,
    "username": "johndoe"
}

### POST /auth/login

Login with credentials.

Request body:

{
    "username": "johndoe",
    "password": "StrongP@ssw0rd!"
}

Response (200):

{
    "access_token": "eyJhbGciOiJIUzI1NiIs...",
    "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
    "token_type": "bearer",
    "expires_in": 900,
    "user_id": 1,
    "username": "johndoe"
}

### POST /auth/login (with 2FA)

If 2FA is enabled, include OTP code appended to password:

{
    "username": "johndoe",
    "password": "StrongP@ssw0rd!123456"
}

Last 6 digits are the OTP code.

### POST /auth/refresh

Refresh expired access token.

Request body:

{
    "refresh_token": "eyJhbGciOiJIUzI1NiIs..."
}

Response (200):

{
    "access_token": "eyJhbGciOiJIUzI1NiIs...",
    "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
    "token_type": "bearer",
    "expires_in": 900
}

### POST /auth/2fa/enable

Enable Two-Factor Authentication.

Request body:

{
    "user_id": 1
}

Response:

{
    "secret": "JBSWY3DPEHPK3PXP",
    "qr_code": "iVBORw0KGgoAAAA...",
    "uri": "otpauth://totp/Dripple:johndoe?secret=JBSWY3DPEHPK3PXP"
}

### POST /auth/2fa/verify

Verify and activate 2FA.

Request body:

{
    "user_id": 1,
    "code": "123456"
}

Response:

{
    "status": "2fa_enabled"
}

### POST /auth/2fa/disable

Disable 2FA (requires valid code).

Request body:

{
    "user_id": 1,
    "code": "123456"
}

Response:

{
    "status": "2fa_disabled"
}

### POST /auth/logout

Logout and revoke tokens.

Request body:

{
    "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
    "all_devices": false
}

## Token Details

- Access Token: Expires in 15 minutes
- Refresh Token: Expires in 30 days
- Algorithm: HS256
- Token Type: Bearer

## Error Responses

| Code | Description |
|------|-------------|
| 400 | Bad request (validation error) |
| 401 | Invalid credentials or token |
| 403 | Account suspended or 2FA required |
| 409 | User already exists |
| 429 | Too many requests (rate limited) |
