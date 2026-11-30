# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 the QCM6125-BUILDER authors. This program is free software under the GNU GPL v3 or later; see LICENSE.
import sys,zipfile,glob,os
def rd(b,i):
    v=0;s=0
    while True:
        c=b[i];i+=1;v|=(c&127)<<s;s+=7
        if not c&128:return v,i
def parse(b):
    i=0;name=None;ver=None
    while i<len(b):
        k,i=rd(b,i);f,w=k>>3,k&7
        if w==0:
            v,i=rd(b,i)
            if f==2:ver=v
        elif w==2:
            l,i=rd(b,i);d=b[i:i+l];i+=l
            if f==1:name=d.decode()
        elif w==1:i+=8
        elif w==5:i+=4
    return name,ver
d=sys.argv[1];rows=[]
for p in sorted(glob.glob(d+'/*.apex')+glob.glob(d+'/*.capex')):
    z=zipfile.ZipFile(p)
    n,v=parse(z.read('apex_manifest.pb'))
    rows.append((n,v,p))
out=['<?xml version="1.0" encoding="utf-8"?>','<apex-info-list>']
for n,v,p in rows:
    out.append(f'<apex-info moduleName="{n}" modulePath="/system/apex/{os.path.basename(p)}" preinstalledModulePath="/system/apex/{os.path.basename(p)}" versionCode="{v}" versionName="" isFactory="true" isActive="true" />')
out.append('</apex-info-list>')
open(sys.argv[2],'w').write('\n'.join(out)+'\n');print(len(rows),'apex')
