import csv
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent

BASELINE_CSV = ROOT / "configs" / "baseline.csv"
SOURCE = ROOT / "testmodels"
TARGET = ROOT / "testmodels_original"

ET.register_namespace("xmi", "http://www.omg.org/XMI")
ET.register_namespace(
    "blockchainsystem",
    "http://palladiosimulator.org/BlockchainSystemComponentModel/BlockchainSystem/1.0"
)

with BASELINE_CSV.open(newline="", encoding="utf-8-sig") as file:
    rows = list(csv.DictReader(file))

for row in rows:
    system_id = row["system_config_id"]

    source_dir = SOURCE / "system_models" / f"sys-{system_id}"
    target_dir = TARGET / "system_models" / f"sys-{system_id}"

    shutil.copytree(source_dir, target_dir, dirs_exist_ok=True)

    model_path = target_dir / "Net.blockchainsystem"

    tree = ET.parse(model_path)
    root = tree.getroot()

    for specification in root.findall("CrashSpecification"):
        root.remove(specification)

    tree.write(model_path, encoding="UTF-8", xml_declaration=True)

    print(f"Generated original system model: sys-{system_id}")

shutil.copytree(
    SOURCE / "attack_models",
    TARGET / "attack_models",
    dirs_exist_ok=True
)

print("Done.")