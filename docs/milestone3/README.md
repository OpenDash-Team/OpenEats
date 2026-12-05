# Milestone 3 deployment

These instructions run the submitted prebuilt images without rebuilding. Install Docker with Compose and download `frontend-m3.tar` and `backend-m3.tar` using the submission links.

1. Load both images (use the paths to your downloaded files):

   ```bash
   docker load -i frontend-m3.tar
   docker load -i backend-m3.tar
   ```

2. From the repository root, start the application:

   ```bash
   docker compose -f docs/milestone3/compose.yaml up --no-build -d
   ```

3. Open http://localhost:8000. The API documentation is at http://localhost:8000/api/v1/docs.

The `demo-data` folder is mounted into the backend. It contains the initial JSON data and is modified during use. On Linux, ensure this directory is writable by user ID 1000 (the user inside the backend container). To reset the demonstration, restore the files from `backend/sample-data`.

| Role | Email | Password |
|---|---|---|
| Customer | customer@openeats.com | password123 |
| Owner | owner@openeats.com | password123 |
| Admin | admin@openeats.com | password123 |

To stop the application:

```bash
docker compose -f docs/milestone3/compose.yaml down
```

The copies of the Dockerfiles and nginx configuration in this directory document how the images were built. The repository's root Compose file can build the images from source when needed.
