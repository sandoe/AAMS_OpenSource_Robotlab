from pathlib import Path
import json
import subprocess
import numpy as np
from PIL import Image, ImageOps, ImageDraw

root = Path(__file__).resolve().parents[1]
output = root / '_generator/pdf_qa'
output.mkdir(exist_ok=True)
report = {}
thumbs = []
for relative in ('05_assembly_guide/samleguide.pdf','03_cad_and_drawings/2d_vector/DLT-SPLIT-01.pdf'):
    pdf = root / relative
    prefix = output / pdf.stem
    subprocess.run(['pdftoppm','-scale-to','1100','-png',str(pdf),str(prefix)],check=True)
    pages = sorted(output.glob(pdf.stem+'-*.png'))
    counts = []
    for path in pages:
        image = Image.open(path).convert('RGB')
        dark = int(np.sum(np.asarray(image.convert('L')) < 128))
        assert dark > 0, path
        counts.append(dark)
        thumb = ImageOps.pad(image,(300,430),color='white')
        ImageDraw.Draw(thumb).text((5,415),path.stem,fill='black')
        thumbs.append(thumb)
    report[relative] = dict(pages=len(pages),dark_pixels_per_page=counts,threshold=128,render_max_dimension=1100)
canvas = Image.new('RGB',(1200,430*((len(thumbs)+3)//4)),'#cccccc')
for i,t in enumerate(thumbs): canvas.paste(t,((i%4)*300,(i//4)*430))
canvas.save(output/'contact_sheet.png')
(root/'_generator/verify_delta_pdfs_report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
