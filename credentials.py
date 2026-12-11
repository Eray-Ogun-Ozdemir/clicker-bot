"""Passwords for recordings, kept in the macOS Keychain or Windows Credential Manager, never in the file."""
import sys
from urllib.parse import urlsplit

from i18n import t


def credential_store():
    if sys.platform == "darwin":
        from mac_credentials import Keyring
        return Keyring()
    if sys.platform == "win32":
        from keyring.backends.Windows import WinVaultKeyring
        return WindowsStore(WinVaultKeyring())
    raise ValueError(t("Parola saklama macOS ve Windows üzerinde destekleniyor."))


class WindowsStore:
    """Credential Manager with the same delete_password contract as mac_credentials."""

    def __init__(self, backend):
        self.backend = backend
        self.get_password = backend.get_password
        self.set_password = backend.set_password

    def has_password(self, service, account):
        return self.backend.get_password(service, account) is not None

    def delete_password(self, service, account):
        from keyring.errors import PasswordDeleteError
        try:
            self.backend.delete_password(service, account)
        except PasswordDeleteError:
            return False
        return True


def credential_service(url):
    return "Clicker Bot " + origin_of(url)


def stored_credentials(data):
    """(service, account) pairs of the passwords a recording refers to."""
    return sorted({(credential_service(step["url"]), step["credential"])
                   for step in data["steps"] if step["action"] == "password" and step.get("credential")})


def missing_credentials(data):
    """The recording's password references that have no stored password on this device."""
    pairs = stored_credentials(data)
    if not pairs:
        return []
    store = credential_store()
    return [pair for pair in pairs if not store.has_password(*pair)]


def save_credentials(data, password):
    """Store (or replace) the password for every password step of the recording on this device."""
    pairs = stored_credentials(data)
    if not password or not pairs:
        raise ValueError(t("Kaydedilecek parola bulunamadı."))
    store = credential_store()
    for service, account in pairs:
        store.delete_password(service, account)
        store.set_password(service, account, password)
    return len(pairs)


def delete_credentials(data):
    """Remove the recording's passwords from this device. Returns how many were found."""
    pairs = stored_credentials(data)
    if not pairs:
        return 0
    store = credential_store()
    return sum(store.delete_password(service, account) for service, account in pairs)


def origin_of(url):
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise ValueError(t("Parola kullanmak için HTTPS adresi gerekli."))
    return "https://" + parts.netloc.lower()


def fill_password(target, origin, password):
    # Check the document and field in the same call that writes the secret.
    ok = target.evaluate("""(el, [origin, value]) => {
        if (location.origin !== origin || !(el instanceof HTMLInputElement)
            || el.type !== 'password') return false;
        const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
        setter.call(el, value);
        el.dispatchEvent(new Event('input', {bubbles:true}));
        el.dispatchEvent(new Event('change', {bubbles:true}));
        return true;
    }""", [origin, password])
    if not ok:
        raise ValueError(t("Parola alanı veya site adresi değişti."))
