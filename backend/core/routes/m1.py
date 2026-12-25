from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from ..forms import W2WPasswordResetForm
from ..views import public as p

urlpatterns = [
    path("", p.landing, name="landing"),
    path("login/", p.login_view, name="login"),
    path("register/", p.register_view, name="register"),
    path("awaiting/", p.awaiting, name="awaiting"),
    path("logout/", p.logout_view, name="logout"),
    path("dashboard/", p.dashboard, name="dashboard"),
    # Forgot password
    path("password-reset/", auth_views.PasswordResetView.as_view(
        template_name="auth/password_reset.html", form_class=W2WPasswordResetForm, email_template_name="auth/password_reset_email.txt",
        subject_template_name="auth/password_reset_subject.txt", success_url=reverse_lazy("password_reset_done")), name="password_reset"),
    path("password-reset/sent/", auth_views.PasswordResetDoneView.as_view(template_name="auth/password_reset_done.html"), name="password_reset_done"),
    path("reset/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="auth/password_reset_confirm.html", success_url=reverse_lazy("password_reset_complete")), name="password_reset_confirm"),
    path("reset/done/", auth_views.PasswordResetCompleteView.as_view(template_name="auth/password_reset_complete.html"), name="password_reset_complete"),
]
