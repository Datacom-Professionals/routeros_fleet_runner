"""Static deployment contract tests."""

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
APACHE_SITE = ROOT / "apache" / "routeros-fleet-runner.conf"


def test_apache_site_has_secure_loopback_proxy_contract():
    config = APACHE_SITE.read_text()
    assert "<VirtualHost *:80>" in config
    assert "<VirtualHost *:443>" in config
    assert "Redirect permanent" in config
    assert "ProxyPreserveHost On" in config
    assert "ProxyAddHeaders On" in config
    assert 'RequestHeader set X-Forwarded-Proto "https"' in config
    assert "RequestHeader set X-Forwarded-Host" in config
    assert 'RequestHeader set X-Forwarded-Prefix "/fleetrunner"' in config
    assert "ProxyPass /fleetrunner/ http://127.0.0.1:8085/" in config
    assert "ProxyPassReverse /fleetrunner/ http://127.0.0.1:8085/" in config
    assert "SSLCertificateFile" in config
    assert "SSLCertificateKeyFile" in config


def test_deployment_scripts_use_apache_and_preserve_loopback_binding():
    install = (ROOT / "install.sh").read_text()
    update = (ROOT / "update.sh").read_text()
    backup = (ROOT / "backup.sh").read_text()
    web_unit = (ROOT / "systemd" / "routeros-fleet-runner.service").read_text()

    assert "apt-get install -y" in install
    assert "apache2" in install
    assert "a2enmod proxy proxy_http headers ssl" in install
    assert "a2ensite routeros-fleet-runner.conf" in install
    assert "apache2ctl configtest" in install
    assert "apache2ctl configtest" in update
    assert "systemctl reload apache2" in update
    assert "/etc/apache2/sites-available/routeros-fleet-runner.conf" in backup
    assert "--bind 127.0.0.1:8085" in web_unit


def test_manage_script_can_run_by_absolute_path():
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "manage.py"), "--help"],
        cwd="/tmp",
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "create-user" in result.stdout
