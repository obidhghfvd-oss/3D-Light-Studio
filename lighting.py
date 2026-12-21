import numpy as np
import pandas as pd

def channels(points, pitch, gap, color, power):
    # X is depth; the source panel lies in the YZ plane.
    q = np.rint(points / pitch).astype(int)
    q = np.unique(q, axis=0)
    q -= q.min(axis=0)
    ids = [f'LED_{y}_{z}' for x,y,z in q]
    df = pd.DataFrame({'LED':ids,'Y_mm':q[:,1]*pitch,'Z_mm':q[:,2]*pitch,'Depth_mm':q[:,0]*pitch+gap})
    df['Color']=color
    df['Intensity_pct']=power
    df['Enabled']=True
    return df.sort_values(['LED','Depth_mm']).reset_index(drop=True)
