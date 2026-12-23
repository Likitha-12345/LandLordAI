
# API Contract

## Base URL

Local development:

http://localhost:8000/api

## Authentication APIs

### 1. Register

POST /auth/register

Request:

```json
{
  "name": "Test User",
  "email": "test@example.com",
  "password": "StrongPassword123"
}
```

### 2. Login

POST /auth/login

Request:

```json
{
  "email": "test@example.com",
  "password": "StrongPassword123"
}
```

Response:

```json
{
  "access_token": "JWT_TOKEN",
  "token_type": "bearer"
}
```

## Document APIs

### 3. Upload Document

POST /documents/upload

Content-Type: multipart/form-data

Field:
- file

Response:

```json
{
  "document_id": "DOC101",
  "filename": "agreement.pdf",
  "status": "uploaded"
}
```

### 4. Get User Documents

GET /documents

### 5. Get Document Details

GET /documents/{document_id}

### 6. Delete Document

DELETE /documents/{document_id}

## Analysis APIs

### 7. Analyze Contract

POST /analysis/{document_id}/run

### 8. Get Analysis

GET /analysis/{document_id}

Example response:

```json
{
  "document_id": "DOC101",
  "status": "completed",
  "summary": "This is a rental agreement.",
  "parties": [],
  "important_dates": [],
  "payment_terms": [],
  "obligations": [],
  "clauses": [],
  "potential_risks": [],
  "source_references": []
}
```

## Chatbot API

### 9. Ask a Question

POST /chat/{document_id}

Request:

```json
{
  "question": "What is the termination condition?"
}
```

## Comparison API

### 10. Compare Contracts

POST /compare

Content-Type: multipart/form-data

Fields:
- file1
- file2

## Report API

### 11. Download Report

GET /reports/{document_id}

## General Security Rules

- Protected APIs require JWT authentication.
- Users can access only their own documents.
- User identity must be derived from the authenticated token.
- Uploaded files must be validated.
- Never expose API keys or database credentials.
- Application-controlled document data follows a 24-hour retention policy.
- AI-generated answers should include clause or page references where available.
