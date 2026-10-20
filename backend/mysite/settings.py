SECRET_KEY = "hello-world-fixture-secret-key"
DEBUG = True
ALLOWED_HOSTS = ["*"]
INSTALLED_APPS = ["django.contrib.contenttypes", "django.contrib.auth", "rest_framework", "odds"]
ROOT_URLCONF = "mysite.urls"
DATABASES = {}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# POST /odds only, never /odds/ (plan B5).
APPEND_SLASH = False

# JSON only; no auth or sessions, since there is no Django database.
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
}
