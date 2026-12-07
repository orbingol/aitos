"""HTTP API.

Routers, dependencies, and error handlers sit between the client and the services.
A request enters a router, which opens a database session, calls a service, and
returns a response model or an ``{"error": "..."}`` body.
"""
