# Task: Search API

We are building a WealthTech automation platform for advisors, who need to **search across clients and clients' documents** quickly and intelligently.

Implement a simplified **Search API** across clients and documents that supports these cases:

- **Find clients** by matches in their email, name or description.
  Example: the query `NevisWealth` returns the client with email `john.doe@neviswealth.com`.
- **Find documents** by similar terms in their content.
  Example: searching for `address proof` also returns documents that contain `utility bill`.
- **Optional:** a quick summary of a document's content.

## Requirements

- We encourage you to use LLMs to implement the solution as well as possible.
- Follow REST conventions and return proper HTTP codes.
- Document the API (Swagger or Markdown) and extend the model responses where needed.

## OpenAPI endpoints and data model

```yaml
openapi: 3.1.0
info:
  title: API
  version: 1.0.0
paths:
  /clients:
    post:
      request_body:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [first_name, last_name, email]
              properties:
                first_name:
                  type: string
                last_name:
                  type: string
                email:
                  type: string
                  format: email
                description:
                  type: string
                social_links:
                  type: array
                  items:
                    type: string
      responses:
        "201":
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Client"
  /clients/{id}/documents:
    post:
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      request_body:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [title, content]
              properties:
                title:
                  type: string
                content:
                  type: string
      responses:
        "201":
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Document"
  /search:
    get:
      parameters:
        - name: q
          in: query
          required: true
          schema:
            type: string
      responses:
        "200":
          content:
            application/json:
              schema:
                type: array
                items:
                  type: object
components:
  schemas:
    Client:
      type: object
      properties:
        id:
          type: string
        first_name:
          type: string
        last_name:
          type: string
        email:
          type: string
          format: email
        description:
          type: string
        social_links:
          type: array
          items:
            type: string
    Document:
      type: object
      properties:
        id:
          type: string
        client_id:
          type: string
        title:
          type: string
        content:
          type: string
        created_at:
          type: string
          format: date-time
```
