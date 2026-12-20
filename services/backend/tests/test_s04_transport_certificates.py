"""The ephemeral development trust anchor must issue a TLS server leaf."""
import ipaddress
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID

from tools.s04_dev_supervisor import create_tls_certificate


def test_development_supervisor_imports_without_windows_environment_variables():
    backend_root = Path(__file__).resolve().parents[1]
    environment = os.environ.copy()
    environment.pop("LOCALAPPDATA", None)
    script = (
        "import tempfile; from pathlib import Path; "
        "from tools.s04_dev_supervisor import SECRET_DIRECTORY; "
        "assert SECRET_DIRECTORY == Path(tempfile.gettempdir()) / 'NewEraSaaS' / 'S04'"
    )

    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=backend_root,
        env=environment,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_development_tls_certificate_is_a_pinned_ca_issuing_a_server_leaf():
    trust_pem, certificate_pem, key_pem = create_tls_certificate()
    trust = x509.load_pem_x509_certificate(trust_pem.encode("ascii"))
    certificate = x509.load_pem_x509_certificate(certificate_pem.encode("ascii"))
    private_key = serialization.load_pem_private_key(key_pem.encode("ascii"), password=None)

    trust_constraints = trust.extensions.get_extension_for_class(x509.BasicConstraints).value
    certificate_constraints = certificate.extensions.get_extension_for_class(
        x509.BasicConstraints
    ).value
    assert trust_constraints.ca is True
    assert certificate_constraints.ca is False
    assert certificate.issuer == trust.subject
    subject_alt_names = certificate.extensions.get_extension_for_class(
        x509.SubjectAlternativeName
    ).value
    assert subject_alt_names.get_values_for_type(x509.IPAddress) == [ipaddress.ip_address("127.0.0.1")]
    extended_key_usage = certificate.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
    assert list(extended_key_usage) == [ExtendedKeyUsageOID.SERVER_AUTH]
    assert private_key.public_key().public_numbers() == certificate.public_key().public_numbers()
    trust.public_key().verify(
        certificate.signature,
        certificate.tbs_certificate_bytes,
        ec.ECDSA(certificate.signature_hash_algorithm),
    )
