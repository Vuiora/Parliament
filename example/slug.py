def slugify(title):
    """Build a short URL segment from a title."""
    return title.lower().replace(" ", "-")
