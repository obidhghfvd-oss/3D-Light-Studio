import io
import time
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import trimesh

st.set_page_config(page_title='3D Light Studio V3', layout='wide')
st.title('3D Light Studio V3')
st.caption('تصميم عبيد الحربي | شاشة LED افتراضية')
PITCH = 0.03
SIDE = 10.0
N = int(SIDE / PITCH) + 1
LIMIT = 1500000

@st.cache_data(show_spinner=False)
def make_points(raw, ext, shape, size, angles, offset):
    if raw:
        mesh = trimesh.load(io.BytesIO(raw), file_type=ext, force='mesh')
    elif shape == 'كرة':
        mesh = trimesh.creation.icosphere(subdivisions=4)
    elif shape == 'مكعب':
        mesh = trimesh.creation.box()
    else:
        mesh = trimesh.creation.cylinder(radius=0.5, height=1, sections=96)
    if mesh.is_empty or not np.isfinite(mesh.vertices).all():
        raise ValueError('المجسم فارغ أو غير صالح')
    mesh.apply_translation(-mesh.bounds.mean(axis=0))
    extent = float(max(mesh.extents))
    if extent <= 0:
        raise ValueError('أبعاد المجسم غير صالحة')
    mesh.apply_scale(size / extent)
    mesh.apply_transform(trimesh.transformations.euler_matrix(*np.radians(angles)))
    mesh.apply_translation(np.array(offset) + SIDE / 2)
    if np.any(mesh.bounds[0] < 0) or np.any(mesh.bounds[1] > (N-1)*PITCH):
        raise ValueError('المجسم خارج شبكة المسرح. قلل الحجم أو الإزاحة.')
    # Subdivide the surface and snap vertices to the fixed LED lattice.
    # No interior filling and no allocation of the entire volume.
    vertices, faces = trimesh.remesh.subdivide_to_size(mesh.vertices, mesh.faces, max_edge=PITCH/2, max_iter=20)
    ijk = np.unique(np.rint(vertices / PITCH).astype(np.int32), axis=0)
    ijk = ijk[((ijk >= 0) & (ijk < N)).all(axis=1)]
    return ijk

with st.sidebar:
    st.header('إعدادات المجسم')
    upload = st.file_uploader('رفع STL أو OBJ', type=['stl','obj'])
    shape = st.selectbox('مجسم تجريبي', ['كرة','مكعب','أسطوانة'])
    size = st.slider('أكبر بعد للمجسم (متر)', 0.3, 9.0, 3.0, 0.1)
    color = st.color_picker('لون الإضاءة', '#00D9FF')
    brightness = st.slider('شدة الإضاءة %', 0, 100, 90)
    dot = st.slider('حجم النقطة على الشاشة (بكسل)', 1, 8, 2)
    angles = tuple(st.slider('دوران '+a, -180,180,0,5) for a in 'XYZ')
    offset = tuple(st.slider('إزاحة '+a+' (متر)', -4.0,4.0,0.0,0.1) for a in 'XYZ')
    frame = st.checkbox('إظهار حدود المسرح', False)
    axes = st.checkbox('إظهار المحاور', False)
    show = st.checkbox('تشغيل الإضاءات', True)
    spin = st.toggle('🔄 دوران تلقائي حول نفسه', False)
    spin_axis = st.selectbox('محور الدوران التلقائي', ['Z','X','Y'])
    spin_speed = st.slider('سرعة الدوران (درجة/ثانية)', 5, 90, 15)
    run = st.button('تحديث المجسم', type='primary')

# Cache the geometry independently of color and display settings.
try:
    if run or 'points' not in st.session_state:
        with st.spinner('حساب نقاط السطح الخارجي...'):
            st.session_state.spin_angle = 0.0
            st.session_state.points = make_points(upload.getvalue() if upload else None, upload.name.rsplit('.',1)[-1].lower() if upload else '', shape, size, angles, offset)
    ijk = st.session_state.points
except Exception as e:
    st.error(str(e))
    st.stop()

st.info('بعد تغيير الملف أو الحجم أو الدوران أو الإزاحة اضغط تحديث المجسم. اللون والشدة يتغيران مباشرة.')
a,b,c = st.columns(3)
a.metric('إضاءات المسرح الافتراضية', f'{N**3:,}')
b.metric('الإضاءات العاملة', f'{len(ijk) if show and brightness else 0:,}')
c.metric('التباعد الثابت', '3 cm')
st.session_state.setdefault('spin_angle', 0.0)
st.session_state.spin_last = time.monotonic()

@st.fragment(run_every=0.25 if spin else None)
def render_stage():
    now = time.monotonic()
    if spin:
        st.session_state.spin_angle = (st.session_state.spin_angle + (now-st.session_state.spin_last)*spin_speed)%360
    st.session_state.spin_last = now
    angle = st.session_state.spin_angle
    fig = go.Figure()
    # Limit browser rendering only; exported coordinates remain complete.
    step = max(1, int(np.ceil(len(ijk)/(100000 if spin else LIMIT))))
    p = ijk[::step] * PITCH
    if angle:
        center = (ijk.min(axis=0) + ijk.max(axis=0)) * PITCH / 2
        rotation = trimesh.transformations.rotation_matrix(np.radians(angle), np.eye(3)['XYZ'.index(spin_axis)])[:3,:3]
        p = np.rint(((p-center) @ rotation.T + center)/PITCH)*PITCH
        p = p[((p>=0)&(p<=(N-1)*PITCH)).all(axis=1)]
    rgb = tuple(round(int(color[i:i+2],16)*brightness/100) for i in (1,3,5))
    if show and brightness:
        fig.add_trace(go.Scatter3d(x=p[:,0],y=p[:,1],z=p[:,2],mode='markers',marker=dict(size=dot,color=f'rgb{rgb}',opacity=1),hoverinfo='skip',name='LED'))
    if frame:
        for a in (0,SIDE):
            for b in (0,SIDE):
                for x,y,z in [([0,SIDE],[a,a],[b,b]),([a,a],[0,SIDE],[b,b]),([a,a],[b,b],[0,SIDE])]:
                    fig.add_trace(go.Scatter3d(x=x,y=y,z=z,mode='lines',line=dict(color='#555555',width=2),hoverinfo='skip',showlegend=False))
    axis = dict(range=[0,SIDE],visible=axes,showbackground=False,showgrid=axes,zeroline=False,color='#aaaaaa')
    fig.update_layout(paper_bgcolor='black',plot_bgcolor='black',font_color='white',showlegend=False,margin=dict(l=0,r=0,t=0,b=0),height=720,uirevision='stage',scene=dict(bgcolor='black',xaxis=axis,yaxis=axis,zaxis=axis,aspectmode='cube',camera=dict(eye=dict(x=1.5,y=1.5,z=1.1))))
    st.plotly_chart(fig,use_container_width=True,config={'displaylogo':False,'scrollZoom':True})
    if step>1:
        st.warning('تم تخفيف عدد نقاط المعاينة لحماية المتصفح.')

render_stage()
st.caption("التصدير يحفظ المجسم الأساسي قبل الدوران التلقائي. قد تُقص النقاط التي تخرج عن حدود المسرح أثناء الدوران.")
if st.button('تجهيز ملف الإحداثيات CSV'):
    df = pd.DataFrame(ijk,columns=['ix','iy','iz'])
    for a in 'xyz':
        df[a+'_m'] = df['i'+a]*PITCH
    df['led_id'] = (df.ix.astype('int64')*N+df.iy)*N+df.iz
    df['color'] = color
    df['brightness_percent'] = brightness if show else 0
    st.download_button('تحميل CSV',df.to_csv(index=False).encode(),'led_points.csv','text/csv')
st.caption('محاكاة رقمية فقط؛ لا تحتاج إلى LED حقيقية. تقريب السطح إلى أقرب نقاط الشبكة، وليس محاكاة فيزيائية للضوء.')
