"""Adapt a pinned Apache-2.0 KNIME template into the split audit .knwf."""
import hashlib
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent / 'knime'
TEMPLATE = HERE / "template.knwf"
OUTPUT = Path(__file__).resolve().parent / "DiniMeak_MENPS_Audit.knwf"
SOURCE_URL = "https://github.com/knime-oss/knime-python-extension-template/blob/14e379adfc9bd53f29b81267dd03ae14c3619b46/demo/Example_with_Python_node.knwf"


def main():
    with zipfile.ZipFile(TEMPLATE) as source, zipfile.ZipFile(OUTPUT, "w", compression=zipfile.ZIP_DEFLATED) as target:
        for original in source.namelist():
            name = original.replace("Example_with_Python_node", "DiniMeak_MENPS_Audit")
            name = name.replace("My Template Node (#3)", "Dini Meak MENPS Audit (#3)")
            payload = source.read(original)
            if original.endswith(("workflow.knime", "settings.xml", "workflow-metadata.xml", "workflow.svg")):
                content = payload.decode("utf-8")
                content = content.replace("My Template Node (#3)", "Dini Meak MENPS Audit (#3)")
                content = content.replace("My Template Node", "Dini Meak MENPS Audit")
                content = content.replace("org.tutorial.first_extension", "org.dinimeak.dini_meak_ml")
                content = content.replace('value="TemplateNode"', 'value="MenpsAuditNode"')
                payload = content.encode("utf-8")
            target.writestr(name, payload)
    with zipfile.ZipFile(OUTPUT) as result:
        assert result.testzip() is None
        assert any(name.endswith("workflow.knime") for name in result.namelist())
    print(f"Built {OUTPUT.name} ({OUTPUT.stat().st_size} bytes), template SHA-256 {hashlib.sha256(TEMPLATE.read_bytes()).hexdigest()}")
    print("Source template:", SOURCE_URL)


if __name__ == "__main__":
    main()
