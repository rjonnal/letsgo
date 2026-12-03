import letsgo as lg
import pandas as pd
from matplotlib import pyplot as plt
import numpy as np
import letsgo.plot_configuration_manuscript as pcfg
import config as cfg
import os,sys,glob

pcfg.setup()

data_root = cfg.data_root
output_folder = os.path.join(cfg.figure_folder,'trajectory_plots')
os.makedirs(output_folder,exist_ok=True)

datasets = lg.get_all_datasets(data_root)

# find all the vertical antisaccade datasets
datasets = [ds for ds in datasets if ds.task=='Antisaccade_vertical_SW']

# get the patient_codes and sessions:
patient_codes = list(set([ds.patient_code for ds in datasets]))
sessions = list(set([ds.session for ds in datasets]))

datasets_wr = [ds for ds in datasets if ds.condition=='WR']
datasets_sd = [ds for ds in datasets if ds.condition=='SD']

# trajectories columns of interest:
# 'time_s'
# 'kf_positions_x_deg','kf_positions_y_deg'
# 'kf_velocities_x_deg/s', 'kf_velocities_y_deg/s'

def plot_trajectory(ax,dataset,trial=None):
    df = dataset.get_dataframe('trajectories')
    param = 'kf_velocities_y_deg/s'
    
    if trial is None:
        ax.plot(df['time_s'],df[param],alpha=0.25)
    else:
        ax.plot(df['time_s'],df[param],alpha=0.25,label='T%d'%trial)
        
fig = plt.figure(figsize=(6.5,3))
[ax1,ax2] = fig.subplots(1,2)

for patient_code in patient_codes:
    ax1.clear()
    ax2.clear()
    wr_trial = 1
    sd_trial = 1
    for session in sessions:
        wr = [ds for ds in datasets_wr if (ds.patient_code==patient_code and
                                           ds.session==session)]
        sd = [ds for ds in datasets_sd if (ds.patient_code==patient_code and
                                           ds.session==session)]

        for ds in wr:
            plot_trajectory(ax1,ds,wr_trial)
            wr_trial+=1
        for ds in sd:
            plot_trajectory(ax2,ds,sd_trial)
            sd_trial+=1

    ylim1 = ax1.get_ylim()
    ylim2 = ax2.get_ylim()

    ymin = min(ylim1[0],ylim2[0])
    ymax = max(ylim1[1],ylim2[1])

    ax1.set_ylim((ymin,ymax))
    ax2.set_ylim((ymin,ymax))
    
    plt.suptitle(patient_code)
    plt.pause(1)
            
        

print(patient_codes)
print(sessions)

sys.exit()

dmax_dict = {}
dmax_dict['Smooth_Pursuit_Slow'] = 2.0
dmax_dict['Antisaccade_horizontal_SW'] = 5.0
dmax_dict['Antisaccade_vertical_SW'] = 5.0
dmax_dict['Fixation_30s_PF'] = 1.0
dmax_dict['Lund_Circle_2deg'] = 2.0
dmax_dict['Lund_Circle_3deg'] = 3.0

for ds in datasets:
    tdf = ds.get_dataframe('trajectories')
    
    dmax = dmax_dict[ds.task]
    
    event_types = set(tdf['kf_eye_event_-'])
    events = []
    event_starts = []
    last_event = None
    for idx,row in tdf.iterrows():
        event = row['kf_eye_event_-']
        if event==last_event:
            continue
        else:
            events.append(event)
            event_starts.append(row['time_s'])
        last_event = event

    event_ends = event_starts[1:]+[np.inf]

    plt.cla()
    colors = {'excluded':'w','saccade':'tab:red','drift':'tab:blue','glissade':'tab:green','blink':'w'}

    used_events = []
    for e,es,ee in zip(events,event_starts,event_ends):
        if e in ['excluded','blink']:
            continue
        subdf = tdf[(tdf['time_s']>=es) & (tdf['time_s']<ee)]
        x = np.array(subdf['kf_positions_x_deg'])
        y = np.array(subdf['kf_positions_y_deg'])
        color = colors[e]
        if not e in used_events:
            plt.plot(x,y,color=color,linestyle='-',label=e)
            used_events.append(e)
        else:
            plt.plot(x,y,color=color,linestyle='-')
            
        
    plt.xlim((-dmax,dmax))
    plt.ylim((-dmax,dmax))
    plt.xlabel('x (deg)')
    plt.ylabel('y (deg)')
    plt.axis('equal')
    plt.title('%s\n%s %s %s'%(ds.task,ds.condition,ds.patient_code,ds.timestamp))

    handles, labels = plt.gca().get_legend_handles_labels()
    sorted_pairs = sorted(zip(handles, labels), key=lambda x: x[1])
    handles, labels = zip(*sorted_pairs)

    plt.gca().legend(handles, labels)
    
    outfn = os.path.join(output_folder,
                         '%s_%s_%s_%s.png'%(ds.task,ds.condition,ds.patient_code,ds.timestamp))
    plt.savefig(outfn,dpi=100)
    #plt.pause(0.001)
