# Docker basics

An image is the recipe, a container is the running dish.
- Build: docker build -t app .
- Run with a port: docker run -p 8080:80 app
- See logs: docker logs -f <id>
- Volumes keep data after the container is removed.
Order the Dockerfile so that dependencies are installed before the source is copied. The layer cache then survives code changes.
