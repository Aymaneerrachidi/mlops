# Add presenter notes, jury questions, navigation and evidence zooms.
from pathlib import Path
import json
import fitz
root=Path(__file__).resolve().parent
doc=fitz.open(root/'Soutenance.pdf')
data=json.loads((root/'notes.json').read_text('utf8'))
assert len(doc)==len(data['notes'])==50
assert sum(len(p.get_image_info()) for p in doc)==62
qa={page:pair for page,pair in zip([22,39,40,36,29,32,34,24,19,20,12,49,47,50,21],data['questions'])}
toc=[]
for i,p in enumerate(doc,1):
    who,title,note=data['notes'][i-1]
    if i in [1,16,32]:
        toc.append([1,who+'   /   '+{1:'Produit et parcours',16:'Architecture et données',32:'Modèles et exploitation'}[i],i])
    toc.append([2,f'{i:02}   {title}',i])
    if i in qa:
        q,a=qa[i]
        note+=f'\n\nQuestion du jury\n{q}\n\n{a}'
    annot=p.add_text_annot((434,229),note,icon='Comment')
    annot.set_info(title=who,subject=f'Planche {i} · {title}')
    annot.set_colors(stroke=(.73,.80,.95))
    annot.set_opacity(.7)
    annot.set_open(False)
    annot.set_flags(fitz.PDF_ANNOT_IS_NO_ZOOM | fitz.PDF_ANNOT_IS_NO_ROTATE)
    annot.update()
    # Fit the original evidence to the page on click in compatible readers.
    if i>1:
        for image in p.get_image_info():
            r=fitz.Rect(image['bbox'])
            zoom=min(p.rect.width/r.width,p.rect.height/r.height)
            p.insert_link({'kind':fitz.LINK_GOTO,'from':r,'page':i-1,'to':r.tl,'zoom':zoom})
        p.insert_link({'kind':fitz.LINK_GOTO,'from':fitz.Rect(389,1,449,23),'page':i-1,'to':fitz.Point(0,0),'zoom':1})
# Fit the selected screenshot to the viewport regardless of display DPI.
for page in doc:
    for link in page.get_links():
        r = link['from']
        view = '/Fit' if r.height < 24 else f'/FitR {r.x0} {page.rect.height-r.y1} {r.x1} {page.rect.height-r.y0}'
        doc.xref_set_key(link['xref'], 'A/D', f'[{page.xref} 0 R {view}]')
doc.set_toc(toc)
doc.save(root/'Dini-Meak-Soutenance.pdf',garbage=4,deflate=True)
with fitz.open(root/'Dini-Meak-Soutenance.pdf') as final:
    assert sum(1 for p in final for a in p.annots())==50
    assert sum('Question du jury' in a.info['content'] for p in final for a in p.annots())==15
    assert len(final.get_toc())==53
    print('50 pages, 50 notes, 15 questions, 62 images')
