"""Example usage of the PII Redaction Plugin."""

import logging

from mellea import start_session

from .config import RedactionConfig
from .plugin import PIIRedactionPlugin, PIIViolationError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

# Suppress noisy loggers
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("fancy_logger").setLevel(logging.WARNING)


def example_block_mode():
    """Example 1: Block mode - prevent PII from reaching LLM."""
    print("\n" + "=" * 80)
    print("Example 1: Block Mode (Default)")
    print("=" * 80 + "\n")

    config = RedactionConfig(
        prompt_mode="block",
        response_mode="redact",
    )

    plugin = PIIRedactionPlugin(config)

    with start_session(backend="ollama", plugins=[plugin]) as m:
        # This will be blocked
        print("[Query 1] Prompt with PII:")
        try:
            result = m.instruct("My email is john.doe@example.com and my SSN is 123-45-6789")
            print(f"Response: {result.value}")
        except PIIViolationError as e:
            print(f"✗ BLOCKED: {e}")
            print(f"  PII types detected: {e.pii_types}")

        # This will work (no PII)
        print("\n[Query 2] Prompt without PII:")
        result = m.instruct("What is machine learning?")
        print(f"✓ Response: {result.value[:100]}...")


def example_redact_mode():
    """Example 2: Redact mode - replace PII with placeholders."""
    print("\n" + "=" * 80)
    print("Example 2: Redact Mode")
    print("=" * 80 + "\n")

    config = RedactionConfig(
        prompt_mode="redact",
        response_mode="redact",
    )

    plugin = PIIRedactionPlugin(config)

    with start_session(backend="ollama", plugins=[plugin]) as m:
        print("[Query] Prompt with PII:")
        print("Original: 'Contact me at john@example.com or call (555) 123-4567'")

        result = m.instruct("Contact me at john@example.com or call (555) 123-4567")
        print(f"✓ Processed (PII redacted)")
        print(f"  Response: {result.value[:100]}...")


def example_healthcare_compliance():
    """Example 3: Healthcare domain with HIPAA compliance."""
    print("\n" + "=" * 80)
    print("Example 3: Healthcare Compliance (HIPAA)")
    print("=" * 80 + "\n")

    config = RedactionConfig(
        domain="healthcare",
        prompt_mode="block",
        response_mode="redact",
        enable_audit_log=True,
        retention_days=2555,  # 7 years for HIPAA
        patterns={
            "mrn": r"MRN[-:]?\d{6,}",
            "patient_id": r"PT\d{8}",
        },
    )

    plugin = PIIRedactionPlugin(config)

    with start_session(backend="ollama", plugins=[plugin]) as m:
        print("[Query 1] Medical record number:")
        try:
            result = m.instruct("Patient MRN-123456 needs follow-up")
            print(f"Response: {result.value}")
        except PIIViolationError as e:
            print(f"✗ BLOCKED: {e}")
            print(f"  PII types: {e.pii_types}")

        print("\n[Query 2] General medical question:")
        result = m.instruct("What are the symptoms of diabetes?")
        print(f"✓ Response: {result.value[:100]}...")

    # Generate compliance report
    print("\n" + "-" * 80)
    print("Compliance Report:")
    print("-" * 80)
    report = plugin.get_compliance_report()
    print(f"Total requests: {report['total_requests']}")
    print(f"Total PII detections: {report['total_detections']}")
    print(f"Blocked: {report['blocked_count']}")
    print(f"Redacted: {report['redacted_count']}")
    print(f"PII types detected: {list(report['detections_by_type'].keys())}")


def example_financial_compliance():
    """Example 4: Financial domain with PCI-DSS compliance."""
    print("\n" + "=" * 80)
    print("Example 4: Financial Compliance (PCI-DSS)")
    print("=" * 80 + "\n")

    config = RedactionConfig(
        domain="financial",
        prompt_mode="block",
        response_mode="block",  # Never allow CC in responses
        sensitivity_level="high",
        alert_on_detection=False,  # Would send alerts in production
    )

    plugin = PIIRedactionPlugin(config)

    with start_session(backend="ollama", plugins=[plugin]) as m:
        print("[Query 1] Credit card number:")
        try:
            result = m.instruct("My card is 4532-1234-5678-9010")
            print(f"Response: {result.value}")
        except PIIViolationError as e:
            print(f"✗ BLOCKED: {e}")
            print(f"  PII types: {e.pii_types}")

        print("\n[Query 2] General financial question:")
        result = m.instruct("What is compound interest?")
        print(f"✓ Response: {result.value[:100]}...")


def example_audit_mode():
    """Example 5: Audit mode - log but don't block."""
    print("\n" + "=" * 80)
    print("Example 5: Audit Mode (Monitoring)")
    print("=" * 80 + "\n")

    config = RedactionConfig(
        prompt_mode="audit",
        response_mode="audit",
        enable_audit_log=True,
    )

    plugin = PIIRedactionPlugin(config)

    with start_session(backend="ollama", plugins=[plugin]) as m:
        print("[Query] Prompt with PII (audit mode):")
        result = m.instruct("Email me at test@example.com with updates")
        print(f"✓ Processed (logged but not blocked)")
        print(f"  Response: {result.value[:100]}...")

    # Check audit log
    print("\n" + "-" * 80)
    print("Audit Log:")
    print("-" * 80)
    audit_log = plugin.export_audit_log()
    for entry in audit_log:
        print(f"Request {entry['request_id']}: "
              f"{entry['detection_count']} PII instances detected "
              f"({', '.join(entry['pii_types'])})")


def example_custom_patterns():
    """Example 6: Custom PII patterns for domain-specific data."""
    print("\n" + "=" * 80)
    print("Example 6: Custom PII Patterns")
    print("=" * 80 + "\n")

    config = RedactionConfig(
        prompt_mode="redact",
        patterns={
            "employee_id": r"EMP\d{6}",
            "project_code": r"PROJ-[A-Z]{3}-\d{4}",
            "api_key": r"sk-[a-zA-Z0-9]{32}",
        },
        pattern_labels={
            "employee_id": "[EMPLOYEE_ID_REDACTED]",
            "project_code": "[PROJECT_CODE_REDACTED]",
            "api_key": "[API_KEY_REDACTED]",
        },
    )

    plugin = PIIRedactionPlugin(config)

    with start_session(backend="ollama", plugins=[plugin]) as m:
        print("[Query] Custom PII patterns:")
        print("Original: 'Employee EMP123456 working on PROJ-ABC-1234'")

        result = m.instruct("Employee EMP123456 working on PROJ-ABC-1234")
        print(f"✓ Processed (custom PII redacted)")
        print(f"  Response: {result.value[:100]}...")


def example_sensitivity_levels():
    """Example 7: Different sensitivity levels."""
    print("\n" + "=" * 80)
    print("Example 7: Sensitivity Levels")
    print("=" * 80 + "\n")

    test_text = "Contact: john@example.com, Phone: 123-456-7890, SSN: 123-45-6789"

    for level in ["low", "medium", "high"]:
        print(f"\n[Sensitivity: {level}]")
        config = RedactionConfig(
            prompt_mode="audit",
            sensitivity_level=level,
        )
        plugin = PIIRedactionPlugin(config)

        with start_session(backend="ollama", plugins=[plugin]) as m:
            result = m.instruct(test_text)

        report = plugin.get_compliance_report()
        print(f"  Detections: {report['total_detections']}")
        print(f"  Types: {list(report['detections_by_type'].keys())}")


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("PII Redaction Plugin - Examples")
    print("=" * 80)

    # Run examples
    example_block_mode()
    example_redact_mode()
    example_healthcare_compliance()
    example_financial_compliance()
    example_audit_mode()
    example_custom_patterns()
    example_sensitivity_levels()

    print("\n" + "=" * 80)
    print("All examples completed!")
    print("=" * 80 + "\n")
