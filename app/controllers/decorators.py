from functools import wraps
from flask import flash, g, redirect, url_for


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.current_user is None:
            flash("Please log in to access that page.", "warning")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped
