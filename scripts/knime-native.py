"""Create a native KNIME audit with the installed node settings, no Python extension.
Run before launching KNIME with the new workspace. No precomputed node outputs.
"""
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET
import shutil
import copy
import os

root = Path(__file__).resolve().parents[1]
template = Path(os.environ["LOCALAPPDATA"])/"Programs/KNIME/knime-workspace.zip"
workspace = root/"ml/men/local/phase3-proof/knime"
out = workspace/"Dini Meak - MENPS"
out.mkdir(parents=True, exist_ok=False)
(out/".knwf").touch()
(out/"data").mkdir()
shutil.copyfile(root/"ml/men/addresses.csv",out/"data/addresses.csv")
ns = "http://www.knime.org/2008/09/XMLConfig"
ET.register_namespace("",ns)
source = zipfile.ZipFile(template)
def read(part):
    path = next(n for n in source.namelist() if "Visual Analysis of Sales Data/" in n and part in n and n.endswith(("workflow.knime","settings.xml")))
    return ET.fromstring(source.read(path))
def entry(tree,key):
    return tree.find(f"./*[@key='{key}']")
def write(tree,target):
    target.parent.mkdir(parents=True,exist_ok=True)
    ET.ElementTree(tree).write(target,encoding="utf-8",xml_declaration=True)
def columns(tree,key,columns):
    array=tree.find(f".//*[@key='{key}']")
    for e in list(array):
        array.remove(e)
    for i,name in enumerate([str(len(columns)),*columns]):
        ET.SubElement(array,"{"+ns+"}entry",key="array-size" if i==0 else str(i-1),type="xint" if i==0 else "xstring",value=name)
flow=read("workflow.knime")
nodes=entry(flow,"nodes")
links=entry(flow,"connections")
orig=list(nodes)
link=copy.deepcopy(links[0])
for block in (nodes,links,entry(flow,"annotations")):
    for child in list(block):
        block.remove(child)
for i,(name,label) in enumerate([
    ("CSV Reader","MENPS - adresses"),
    ("Duplicate Row Filter","Adresses uniques"),
    ("Column Filter","Region et lot"),
    ("Duplicate Row Filter","Couples uniques")]):
    node=copy.deepcopy(next(n for n in orig if name in entry(n,"node_settings_file").get("value")))
    node.set("key","node_"+str(i))
    entry(node,"id").set("value",str(i+1))
    folder=name+" (#"+str(i+1)+")"
    entry(node,"node_settings_file").set("value",folder+"/settings.xml")
    bounds=entry(entry(node,"ui_settings"),"extrainfo.node.bounds")
    entry(bounds,"0").set("value",str(70+185*i))
    entry(bounds,"1").set("value","120")
    nodes.append(node)
    settings=read(name+" (#")
    entry(settings,"state").set("value","IDLE")
    entry(entry(settings,"nodeAnnotation"),"text").set("value",label)
    model=entry(settings,"model")
    if i==0:
        model.remove(entry(model,"table_spec_config_Internals"))
        model.find(".//*[@key='path']/*[@key='path']").set("value","addresses.csv")
    else:
        columns(model,"included_names",["address"] if i==1 else ["region","split"])
        columns(model,"excluded_names",["region","split"] if i==1 else ["address"] if i==2 else [])
        c=copy.deepcopy(link)
        c.set("key","connection_"+str(i-1))
        entry(c,"sourceID").set("value",str(i))
        entry(c,"destID").set("value",str(i+1))
        links.append(c)
    write(settings,out/folder/"settings.xml")
entry(flow,"state").set("value","IDLE")
write(flow,out/"workflow.knime")
print(out)
