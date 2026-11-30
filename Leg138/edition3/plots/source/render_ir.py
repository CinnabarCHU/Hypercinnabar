"""Redraw the eleven Leg 138 interstitial-water suites from the published numerical records."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import re
from pathlib import Path

from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WATER = ROOT / 'disc/core/edition2'
LAYOUT = HERE / 'plot_layout.json'


def rows(path):
    opener = gzip.open if path.suffix == '.gz' else open
    with opener(path, 'rt', newline='', encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


def write_rows(path, records):
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=list(records[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(records)
    data = buf.getvalue().encode('utf-8')
    path.write_bytes(gzip.compress(data, mtime=0) if path.suffix == '.gz' else data)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def point_records(layout, water, depth844, hole848, hole852, table):
    points = []
    for panel in layout['panels']:
        for row in water:
            if int(row['directory_site']) != layout['site']:
                continue
            line = row['source_line']
            depth = depth844.get(line, row['depth_mbsf']) if layout['site'] == 844 else row['depth_mbsf']
            hole = row['hole']
            if layout['site'] == 848:
                hole = hole848[line][-1]
            elif layout['site'] == 852:
                hole = hole852.get(line, hole)
            key_hole = str(layout['site']) + hole
            if layout['site'] == 846 and hole == 'B':
                key_hole = '846C'
            if layout['item_id'] == 'IR09.F30' and hole == 'B':
                key_hole = '884B'
            # The 845 caption reverses the usual open/filled assignment.
            if layout['site'] == 845:
                marker = 'open_circle' if hole == 'C' else 'filled_circle'
            elif layout['site'] == 852 and hole == 'C':
                marker = 'open_square'
            else:
                marker = 'open_circle' if hole == 'A' else 'filled_circle'
            value = row[panel['field']]
            try:
                plotted = float(value)
            except ValueError:
                plotted = None
            points.append(dict(item_id=layout['item_id'], panel=panel['letter'], field=panel['field'],
                         chem_file=row['source_file'], chem_line=line, core=row['core'], section=row['section'],
                         sample_prefix=row['native_sample_prefix'], table=table, chem_hole=row['hole'], plot_hole=hole, figure_caption_symbol_hole=key_hole,
                         chem_depth_literal=row['depth_mbsf'], plot_depth_literal=depth,
                         chem_value_literal=value, marker=marker, status='plotted_numeric' if plotted is not None else
                         ('censored_not_plotted' if '<' in value else 'source_missing_not_plotted')))
    return points


def project(panel, layout, row):
    left, top, right, bottom = panel['source_frame_950x1240']
    value = float(row['chem_value_literal'])
    depth = float(row['plot_depth_literal'])
    return (left + (right-left)*(value-panel['x_min'])/(panel['x_max']-panel['x_min']),
            top + (bottom-top)*depth/layout['y_max'])


def draw(path, layout, points):
    panels = layout['panels']
    left = min(panels[0]['source_frame_950x1240'][0] - 49, min(line[0] for line in layout['caption_geometry'])) - 4
    top = min(p['letter_origin'][1] for p in panels) - 19
    right = panels[-1]['source_frame_950x1240'][2] + 14
    bottom = max(p['source_frame_950x1240'][3] for p in panels)
    caption = layout['caption']
    # Preserve line breaks from the witness. Lettered panel references are bold in print.
    cap_font_size = 12
    def fragments(line):
        return [(s, 'Times-Bold' if re.fullmatch(r'(?:[A-D]\.|Figure [0-9]+\.)', s) else 'Times-Roman')
                for s in re.split(r'(Figure [0-9]+\.|\b[A-D]\.)', line) if s]
    width = max(right, max(line[0]+line[2]+3 for line in layout['caption_geometry'])) - left
    height = layout['caption_geometry'][-1][1] - top + 7
    scale = 0.63
    c = canvas.Canvas(str(path), pagesize=(width*scale, height*scale), pageCompression=1, invariant=1)
    c.setCreator('Leg 138 digital edition');c.setTitle(layout['item_id']+' — Interstitial-water geochemistry')
    c.setSubject('Numerical reconstruction using reported shipboard chemistry and original plate scales.')
    c.scale(scale, scale)
    def x(v):
        return v-left
    def y(v):
        return height-(v-top)
    for panel in panels:
        l,t,r,b = panel['source_frame_950x1240']
        xlo,xhi,dx = panel['x_min'],panel['x_max'],panel['tick_interval']
        dy = layout['y_step']
        def xat(v):
            return x(l+(r-l)*(v-xlo)/(xhi-xlo))
        def yat(v):
            return y(t+(b-t)*v/layout['y_max'])
        c.setStrokeColorRGB(0.12,0.12,0.12)
        c.setFillColorRGB(0.08,0.08,0.08)
        c.setLineWidth(1.15)
        c.rect(x(l),y(b),r-l,b-t)
        for it in range(round((xhi-xlo)/(dx/2))+1):
            v=xlo+it*dx/2
            if v>xhi+1e-6:
                break
            tx=xat(v)
            major = it % 2 == 0
            if it and v < xhi:
                size=7 if major else 4
                c.setLineWidth(0.85)
                c.line(tx,y(t),tx,y(t)-size);c.line(tx,y(b),tx,y(b)+size)
            if major and (panel['label_endpoints'] or xlo < v < xhi):
                label=f'{v:g}'
                if panel['field']=='alkalinity' and layout['site'] in (853,854):
                    label=f'{v:.1f}'
                if layout['item_id']=='IR16.F31' and panel['field'] in ('strontium','ammonia') and v==0:
                    label='8'
                c.setFont('Helvetica',12)
                if it==0:
                    c.drawString(tx-1,y(t)+5,label)
                elif abs(v-xhi)<1e-6:
                    c.drawRightString(tx+1,y(t)+5,label)
                else:
                    c.drawCentredString(tx,y(t)+5,label)
        minor_divisor=5 if layout['site'] in (845,846,847,848,851) else 2
        for it in range(round(layout['y_max']/dy)*minor_divisor+1):
            v=dy*it/minor_divisor
            major=it%minor_divisor==0
            if 0<v<layout['y_max']:
                size=8 if major else 4
                c.line(x(l),yat(v),x(l)+size,yat(v));c.line(x(r),yat(v),x(r)-size,yat(v))
            if major and panel['letter']=='A':
                c.setFont('Helvetica',12);c.drawRightString(x(l)-5,yat(v)-4,f'{v:g}')
        c.setFont('Helvetica',13);c.drawCentredString(x((l+r)/2),y(panel['heading_baseline']),f"{panel['field'].title()} ({panel['unit']})")
        c.setFont('Helvetica-Bold',14)
        lx, ly = panel['letter_origin']
        c.drawString(x(lx), y(ly), panel['letter'])
        if panel['letter']=='A':
            c.saveState();c.translate(x(l)-40,y((t+b)/2));c.rotate(90)
            c.setFont('Helvetica',13);c.drawCentredString(0,0,'Depth (mbsf)');c.restoreState()
        data=[p for p in points if p['panel']==panel['letter'] and p['status']=='plotted_numeric']
        data.sort(key=lambda d: float(d['plot_depth_literal']))
        radius=layout['symbol_diameter']/2
        coords=[project(panel,layout,p) for p in data]
        c.setLineWidth(1.15)
        if coords:
            line=c.beginPath();line.moveTo(x(coords[0][0]), y(coords[0][1]))
            for px,py in coords[1:]:
                line.lineTo(x(px),y(py))
            c.drawPath(line)
        for (px,py),point in zip(coords,data):
            shade=0.09 if point['marker']=='filled_circle' else 1
            c.setFillColorRGB(shade,shade,shade)
            if point['marker']=='open_square':
                c.rect(x(px)-radius,y(py)-radius,radius*2,radius*2,fill=1)
            else:
                c.circle(x(px),y(py),radius,fill=1)
    c.setFillColorRGB(0.08,0.08,0.08)
    for j,line in enumerate(caption):
        lx, ly, printed_width = layout['caption_geometry'][j]
        text=c.beginText(x(lx), y(ly))
        width = sum(stringWidth(s,font,cap_font_size) for s,font in fragments(line))
        text.setHorizScale(100*printed_width/width)
        for s,font in fragments(line):
            text.setFont(font,cap_font_size);text.textOut(s)
        c.drawText(text)
    c.showPage();c.save()


