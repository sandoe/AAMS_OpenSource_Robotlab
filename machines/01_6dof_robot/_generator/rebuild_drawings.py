#!/usr/bin/env python3
"""Rebuild CAD projections from package STL exports, converge TikZ, verify PDF pixels."""
from pathlib import Path
import os
import shutil
import subprocess
import json
ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / '_generator' / 'drawing_work'
WORK.mkdir(exist_ok=True)
os.environ['MPLCONFIGDIR'] = str(WORK / 'mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
import numpy as np
import trimesh
import yaml
from pypdf import PdfReader, PdfWriter
from PIL import Image
TEX = ROOT / '03_cad_and_drawings/2d_vector/tex'
IMAGES = TEX.parent / 'images'
OUT = ROOT / '03_cad_and_drawings/2d_pdf'
IMAGES.mkdir(exist_ok=True)
parts = yaml.safe_load((ROOT / '_generator/robot_params.yaml').read_text())['stl_parts']
meshes = {p['file']: trimesh.load(ROOT / '02_print_files/stl' / p['file'], force='mesh') for p in parts}

def panel(ax, mesh, direction, title):
    # Parallel projection, with depth-sorted shaded triangles (no perspective).
    normal = np.array(direction, dtype=float); normal /= np.linalg.norm(normal)
    right = np.cross([0, 0, 1], normal)
    if np.linalg.norm(right) < .01: right = np.array([1., 0, 0])
    right /= np.linalg.norm(right); up = np.cross(normal, right)
    basis = np.array([right, up, normal]).T
    vertices = (mesh.vertices - mesh.bounds.mean(axis=0)) @ basis
    tri = vertices[mesh.faces]
    order = np.argsort(tri[:,:,2].mean(axis=1))
    shade = .35 + .55 * np.abs(mesh.face_normals @ normal)
    colors = np.column_stack([shade*.65, shade*.8, shade, np.ones(len(shade))])
    ax.add_collection(PolyCollection(tri[order,:,:2], facecolors=colors[order], linewidths=0, rasterized=True))
    ax.autoscale_view(); ax.set_aspect('equal'); ax.margins(.08); ax.axis('off'); ax.set_title(title, fontsize=7, pad=2)

for i in range(7):
    selected = parts if i == 0 else [p for p in parts if p['group'] == f'PART-{i:02}']
    if i == 0:
        fig, axes = plt.subplots(5, 6, figsize=(12, 10))
        for ax, p in zip(axes.flat, selected): panel(ax, meshes[p['file']], (1,-1,.8), Path(p['file']).stem)
        for ax in list(axes.flat)[len(selected):]: ax.axis('off')
        fig.suptitle('Exploded parts layout - 27 authoritative STL exports (NTS)', fontsize=12)
    else:
        fig, axes = plt.subplots(3, len(selected), figsize=(max(8,len(selected)*1.8), 6), squeeze=False)
        for col,p in enumerate(selected):
            for row,(direction,label) in enumerate([((0,-1,0),'Front XZ'),((0,0,1),'Top XY'),((1,-1,.8),'Isometric')]):
                panel(axes[row,col], meshes[p['file']], direction, Path(p['file']).stem+' / '+label)
    fig.tight_layout(pad=.5)
    fig.savefig(IMAGES / f'cad_sheet_{i:02}.png', dpi=200, facecolor='white'); plt.close(fig)
shutil.copy2(IMAGES/'cad_sheet_00.png', IMAGES/'cad_sheet_00_exploded.png')
writer = PdfWriter()
metrics = {}
for source in sorted(TEX.glob('*.tex')):
    # Compile in the source directory so graphicspath remains portable.
    subprocess.run(['latexmk','-pdf','-g','-interaction=nonstopmode','-halt-on-error', '-outdir='+str(WORK),source.name],cwd=TEX,check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    # Explicit extra pass and latexmk convergence cover remember-picture positions.
    subprocess.run(['pdflatex','-interaction=nonstopmode','-halt-on-error','-output-directory='+str(WORK),source.name],cwd=TEX,check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    subprocess.run(['latexmk','-pdf','-interaction=nonstopmode','-halt-on-error','-outdir='+str(WORK),source.name],cwd=TEX,check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    pdf = OUT / (source.stem+'.pdf'); shutil.copy2(WORK/pdf.name,pdf)
    reader=PdfReader(pdf); assert len(reader.pages)==1
    writer.add_page(reader.pages[0])
with (OUT/'AAMS_6DOF_Robot_Tegningssaet_Komplet.pdf').open('wb') as f: writer.write(f)
for pdf in sorted(OUT.glob('*.pdf')):
    prefix=WORK/pdf.stem
    subprocess.run(['pdftoppm','-r','100','-png',str(pdf),str(prefix)],check=True)
    counts=[]
    for png in sorted(WORK.glob(pdf.stem+'-*.png')):
        a=np.array(Image.open(png).convert('L')); count=int((a<128).sum()); assert count>10000,(pdf,count)
        counts.append(count)
    metrics[pdf.name]=counts
    if len(counts)==1: shutil.copy2(next(WORK.glob(pdf.stem+'-*.png')),OUT/(pdf.stem+'.png'))
(ROOT/'_generator/drawing_verification.json').write_text(json.dumps({'dpi':100,'dark_threshold':128,'dark_pixels':metrics},indent=2)+'\n')
print(json.dumps(metrics,indent=2))
for base in (WORK,TEX):
    for p in base.iterdir():
        if p.suffix in {'.aux','.log','.fls','.fdb_latexmk','.out','.toc'}: p.unlink()

shutil.rmtree(WORK)  # Only intermediates created by this build.
