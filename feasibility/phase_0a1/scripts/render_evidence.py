"""Optional reproduction of the examined Coforge note, from archived PDF."""
from pathlib import Path
import pymupdf
p=Path(__file__).resolve().parents[1]/'evidence'
with pymupdf.open(p/'COFORGE.pdf') as doc:
 raw=doc[17].get_pixmap(matrix=pymupdf.Matrix(1.15,1.15)).tobytes('png')
 f=p/'co18.png'
 if f.exists():assert f.read_bytes()==raw
 else:f.write_bytes(raw)
