import streamlit as st
import numpy as np
import trimesh
import plotly.graph_objects as go
from geometry import load_mesh, surface_points
from lighting import channels
from materials import MATERIALS
from controller import export_json

st.set_page_config(page_title='3D Light Studio',layout='wide',page_icon='💡')
st.title('💡 3D Light Studio')
st.caption('تصميم انمار عبيدالحربي | V1.0 — محاكاة هندسية')
@st.cache_data(show_spinner=False)
def calculate(data, ext, size, pitch, demo):
    if data is None:
        mesh = trimesh.creation.icosphere(subdivisions=3) if demo=='كرة' else trimesh.creation.box() if demo=='مكعب' else trimesh.creation.cylinder(radius=1,height=2)
        mesh.apply_translation(-mesh.bounds[0]); mesh.apply_scale(size/max(mesh.extents))
    else:
        mesh=load_mesh(data,ext,size)
    return surface_points(mesh,pitch)

with st.sidebar:
    st.header('إعدادات المجسم')
    upload=st.file_uploader('استيراد STL / OBJ',type=['stl','obj'])
    demo=st.selectbox('مجسم تجريبي',['كرة','مكعب','أسطوانة'])
    size=st.slider('أكبر بُعد للمجسم (mm)',20,500,200)
    pitch=st.slider('تباعد النقاط (mm)',2,25,5)
    gap=st.slider('بعد المجسم عن اللوحة (mm)',0,200,30)
    diameter=st.slider('قطر النقطة المستهدف (mm)',0.5,10.0,2.0,0.5)
    color=st.color_picker('لون الإضاءة','#00CCFF')
    power=st.slider('شدة الإضاءة (%)',0,100,85)
    material=st.selectbox('المادة الافتراضية',list(MATERIALS))
    mode=st.radio('معالجة الأعماق',['كل نقاط السطح','أقرب نقطة لكل LED','أبعد نقطة لكل LED'])
    on=st.toggle('تشغيل الإضاءة',True)
    beams=st.checkbox('إظهار مسارات الأشعة الافتراضية',False)
try:
    with st.spinner('جاري تقسيم السطح...'):
        points=calculate(upload.getvalue() if upload else None,upload.name.rsplit('.',1)[-1].lower() if upload else '',size,pitch,demo)
        df=channels(points,pitch,gap,color,power)
except Exception as e:
    st.error(str(e)); st.stop()
if mode=='أقرب نقطة لكل LED': df=df.drop_duplicates('LED',keep='first')
if mode=='أبعد نقطة لكل LED': df=df.drop_duplicates('LED',keep='last')
with st.expander('التحكم المستقل في الإضاءات والأعماق'):
    selected=st.selectbox('اختر LED',df.LED.unique())
    subset=df[df.LED==selected]
    edited=st.data_editor(subset,disabled=['LED','Y_mm','Z_mm'],hide_index=True,key=f'edit_{selected}_{size}_{pitch}_{gap}_{color}_{power}_{mode}_{demo}_{upload.name if upload else "demo"}',column_config={'Depth_mm':st.column_config.NumberColumn(min_value=0.0,max_value=1000.0,required=True),'Intensity_pct':st.column_config.NumberColumn(min_value=0,max_value=100,required=True),'Color':st.column_config.TextColumn(validate=r'^#[0-9a-fA-F]{6}$',required=True)})
    df.loc[edited.index,edited.columns]=edited
    st.caption('تعديلات هذا المحرر تخص القناة المختارة؛ لا تمثل أوامر جهاز فعلي.')
active=df[df.Enabled & (df.Intensity_pct>0)] if on else df.iloc[:0]
cols=st.columns(3); cols[0].metric('النقاط',len(df)); cols[1].metric('قنوات LED',df.LED.nunique()); cols[2].metric('قنوات متعددة الأعماق',int((df.groupby('LED').size()>1).sum()))
opacity,scale=MATERIALS[material]
fig=go.Figure()
# Plotly marker diameter is in screen pixels, not physical millimetres.
colors=[f'rgba({int(c[1:3],16)},{int(c[3:5],16)},{int(c[5:7],16)},{p/100*opacity})' for c,p in zip(active.Color,active.Intensity_pct)]
fig.add_trace(go.Scatter3d(x=active.Depth_mm,y=active.Y_mm,z=active.Z_mm,mode='markers',marker=dict(size=max(1,diameter*scale*1.5),color=colors),name='السطح الضوئي',text=active.LED))
panel=df.drop_duplicates('LED')
fig.add_trace(go.Scatter3d(x=np.zeros(len(panel)),y=panel.Y_mm,z=panel.Z_mm,mode='markers',marker=dict(size=2,color='#555555'),name='لوحة LED'))
if beams and on:
    x=[];y=[];z=[]
    for r in active.head(3000).itertuples():
        x.extend([0,r.Depth_mm,None]);y.extend([r.Y_mm,r.Y_mm,None]);z.extend([r.Z_mm,r.Z_mm,None])
    fig.add_trace(go.Scatter3d(x=x,y=y,z=z,mode='lines',line=dict(color=color,width=1),opacity=.15,name='مسارات افتراضية'))
    if len(active)>3000: st.caption('عرض أول 3000 شعاع فقط لتخفيف الحمل.')
fig.update_layout(template='plotly_dark',paper_bgcolor='black',plot_bgcolor='black',height=620,margin=dict(l=0,r=0,t=0,b=0),scene=dict(bgcolor='black',aspectmode='data',xaxis_title='X: العمق',yaxis_title='Y',zaxis_title='Z'))
st.plotly_chart(fig,use_container_width=True)
st.info('العمق المستهدف ليس طول شعاع يمكن ضبطه بشدة LED. المواد وقطر العلامات في العرض مؤثرات بصرية تقريبية فقط. القنوات متعددة الأعماق تحتاج آلية عرض متزامنة.')
a,b=st.columns(2)
a.download_button('تحميل CSV',df.to_csv(index=False).encode('utf-8-sig'),'lighting.csv','text/csv')
b.download_button('تحميل JSON',export_json(df,pitch,gap,material),'lighting.json','application/json')
