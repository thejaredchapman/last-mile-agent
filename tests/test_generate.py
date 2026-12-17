import os
import subprocess
import sys

from last_mile.data.generate import generate


def _run(out, hash_seed):
    subprocess.run(
        [sys.executable, "-m", "last_mile.data.generate", "--out", str(out)],
        check=True,
        env={**os.environ, "PYTHONHASHSEED": hash_seed},
    )
    return out.read_bytes()


def test_separate_processes_produce_identical_bytes(tmp_path):
    assert _run(tmp_path / "a.json", "1") == _run(tmp_path / "b.json", "2")


def test_different_seed_changes_data():
    assert generate(1) != generate(2)


def _luhn_ok(number):
    total = 0
    for index, char in enumerate(reversed(number)):
        digit = int(char)
        if index % 2:
            digit = digit * 2 - 9 if digit > 4 else digit * 2
        total += digit
    return total % 10 == 0


def test_contact_details_are_fixtures_only():
    for customer in generate()["customers"]:
        assert customer["email"].endswith(("@example.com", "@example.org"))
        assert "555-01" in customer["phone"]
        assert len(customer["card"]) == 16 and _luhn_ok(customer["card"])


def test_emails_and_order_numbers_are_unique():
    data = generate()
    for rows, key in [(data["customers"], "email"), (data["orders"], "order_no")]:
        assert len({row[key] for row in rows}) == len(rows)
