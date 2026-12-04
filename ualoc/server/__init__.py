"""UA Localizer web app: FastAPI + Jinja2, same conventions as the ADC web
(D:\\phan tich\\adc-cloud-pipeline\\web): Cloudflare Access in front, JWT checked in
the app, users table with UA/ADMIN roles. The job worker runs in the same process
so the Azure free-tier rate limit is shared by jobs and voice previews."""
