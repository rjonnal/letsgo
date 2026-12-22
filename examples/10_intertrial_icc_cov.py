import letsgo as lg
import config as cfg
import pandas as pd
import numpy as np
import sys,os
import pingouin as pg
from matplotlib import pyplot as plt
from letsgo import plot_configuration_manuscript as pcfg

pcfg.setup()
plt.rcParams['font.size'] = 6
markersize = 3

"""This script gets all of the available parameters (aggregated dependent
variables) from a set of recordings (everything located below cfg.data_root),
and stores them all in a single CSV file, if necessary, and then illustrates
how to use pandas to calculate ICC and COV for trials within the same session."""

os.makedirs(cfg.summary_folder,exist_ok=True)
summary_df_fn = os.path.join(cfg.summary_folder,'summary.csv')

try:
    df = pd.read_csv(summary_df_fn)
except FileNotFoundError:
    datasets = lg.get_all_datasets(cfg.data_root)
    datasets = [d for d in datasets if d.condition=='WR']
    rows = []

    # make a huge dataframe with dataset info (patient, task, session, trial, and all params)
    count = 0
    for ds in datasets:
        print(count,ds.dataset_location)
        d = ds.get_aggregated_params()
        rows.append(d)
        count+=1

    df = pd.DataFrame(rows)

    df.to_csv(summary_df_fn,index=False)


def get_icc(df,param,raters,targets='patient_code'):
    try:
        icc_results = pg.intraclass_corr(data=df,
                                         targets=targets,
                                         raters=raters,
                                         ratings=param)
        icc2 = icc_results[icc_results['Type']=='ICC(A,1)']
        result = float(icc2['ICC'].iloc[0])
    except Exception as e:
        result = np.nan
    return result

    
# get the columns of df that are numerical
params = []
for col in df.columns:
    # we're only going to include MEAN values from the distributional_aggregated parameters
    if (col.find('MEAN')==-1 and col.find('None')==-1):
        continue

    # check if the column's dtype is numeric, and use the param if it is:
    dtype = df[col].dtype
    if dtype in ['float64','int64']:
        params.append(col)
        
def repair_param(param):
    return '_'.join(param.replace('(','').replace(')','').replace(',','').replace("'","").replace('/','_per_').replace('^','').split())

        
# get unique tasks, patient_codes, conditions, and sessions
tasks = df['task'].unique()
patient_codes = df['patient_code'].unique()
conditions = df['condition'].unique()
sessions = df['session'].unique()
conditions = conditions[::-1]

# add an abbreviation column
df['patient_abbreviation'] = [k.replace('NeuroSleep','NS').replace('_','') for k in df['patient_code']]

# make a folder for storing subset dataframes for sanity checking
output_folder = os.path.join(cfg.output_folder,'icc_output')
os.makedirs(output_folder,exist_ok=True)

# iterate through all subject/session/condition/task combinations
# to see which ones have a minimum of 2 trials
output_df_rows = []

fig = plt.figure(figsize=(3.5,3))
ax = fig.subplots()

output_df = []

colors = pcfg.colors

for task in tasks:
    for condition in conditions:
        print(task,condition)

        tc_df = df[(df['task']==task)&(df['condition']==condition)]

        # for a given task-combination, let's iterate through the parameters;
        # for each param, let's make a neat, manageable dataframe
        
        for param in params:
            # reformat the parameter string
            rparam = repair_param(param)
            row = {'task':task, 'condition':condition, 'param':rparam}
            
            tcp_df = tc_df[['patient_abbreviation','patient_code','session',param]].copy()

            # reset the index to consecutive numbering, and then remove
            # any rows where param=nan
            tcp_df = tcp_df.reset_index(drop=True)
            tcp_df = tcp_df.dropna(subset=[param])

            # for each patient and session combo, count and number the trials
            # this will require rebuilding tcp_df
            tcp_df_new = []
            for patient_code in patient_codes:
                for session in sessions:
                    sub_df = tcp_df[(tcp_df['patient_code']==patient_code)&(tcp_df['session']==session)].copy()
                    n_trials = len(sub_df)
                    trial_index = np.arange(n_trials)
                    sub_df['n_trials'] = np.ones(n_trials)*n_trials
                    sub_df['trial_index'] = trial_index
                    tcp_df_new.append(sub_df)
            tcp_df = pd.concat(tcp_df_new)
            
            tcp_df_filename = os.path.join(output_folder,'%s_%s_%s.csv'%(task,condition,repair_param(param)))
            tcp_df.to_csv(tcp_df_filename,index=False)

            plot_filename = os.path.join(output_folder,'%s_%s_%s.png'%(task,condition,repair_param(param)))

            
            # now let's do ICC and CoV for trials and sessions
            # for intertrial ICC, let's compute this separately for each session, and record 3 different values
            # we'll need to decide how to present this later; average them? not sure.
            # remove any sessions that have 1 trial only
            tcp_df = tcp_df[tcp_df['n_trials']>1]
            it_iccs = []
            it_covs = []
            for session in sessions:
                sub_df = tcp_df[tcp_df['session']==session]
                # remove any trials in excess of the minimum number
                # for ICC, all groups must contain the same number
                # of measurements
                min_trials = np.min(sub_df['n_trials'])
                sub_df = sub_df[sub_df['trial_index']<min_trials]

                n_patients = len(sub_df['patient_code'].unique())
                # make sure we have enough patients and trials
                try:
                    assert n_patients>=2 and min_trials>=2
                except AssertionError as ae:
                    print(ae,n_patients,min_trials)
                    continue
                icc = get_icc(sub_df,param=param,raters='trial_index')
                cov = np.nanstd(sub_df[param])/np.nanmean(sub_df[param])
                
                it_iccs.append(icc)
                it_covs.append(cov)
                row['n_patients_session_%02d'%session] = n_patients
                row['n_trials_session_%02d'%session] = min_trials
                row['icc_intertrial_session_%02d'%session] = icc
                row['cov_intertrial_session_%02d'%session] = cov
                

            if len(it_iccs):
                row['icc_intertrial_max'] = np.nanmax(it_iccs)
                row['icc_intertrial_min'] = np.nanmin(it_iccs)
                row['icc_intertrial_mean'] = np.nanmean(it_iccs)
                row['icc_intertrial_std'] = np.nanstd(it_iccs)
                row['icc_intertrial_median'] = np.nanmedian(it_iccs)
            else:
                row['icc_intertrial_max'] = np.nan
                row['icc_intertrial_min'] = np.nan
                row['icc_intertrial_mean'] = np.nan
                row['icc_intertrial_std'] = np.nan
                row['icc_intertrial_median'] = np.nan


            row['cov_intertrial_rms'] = np.sqrt(np.mean(np.array(it_covs)**2))

            # now do the intersession icc using the last trial from each session
            sub_df = []
            incomplete_patients = []

            session_params = []
            for session in sessions:
                for patient_code in patient_codes:
                    trial_indices = tcp_df[(tcp_df['session']==session)&(tcp_df['patient_code']==patient_code)]['trial_index']
                    if len(trial_indices)==0:
                        incomplete_patients.append(patient_code)
                        continue
                    #selected_trial = int(np.round(np.median(trial_indices)))
                    selected_trial = int(np.max(trial_indices))
                    rows = tcp_df[(tcp_df['session']==session)&(tcp_df['trial_index']==selected_trial)&(tcp_df['patient_code']==patient_code)]
                    if len(rows)>1:
                        sys.exit('too many matching rows')
                    session_params.append(rows[param])
                    sub_df.append(rows)

            row['cov_intersession'] = np.nanstd(session_params)/np.nanmean(session_params)
            if not len(sub_df):
                row['icc_intersession'] = np.nan
                output_df.append(row)
                continue
            else:
                sub_df = pd.concat(sub_df)
                for ip in incomplete_patients:
                    sub_df = sub_df[sub_df['patient_code']!=ip]

                icc = get_icc(sub_df,param=param,raters='session')
            
                row['icc_intersession'] = icc
                output_df.append(row)

            if np.isnan(row['icc_intersession']):
                continue


            
            # make a scatter plot
            ax.clear()
            #fig.clear()
            xindex = 0
            xlabels = []
            labeled_trials = []
            
            for patient_abbreviation in sorted(sub_df['patient_abbreviation'].unique()):
                for session in sorted(sessions):
                    sub_df = tcp_df[(tcp_df['patient_abbreviation']==patient_abbreviation)&
                                    (tcp_df['session']==session)]
                    param_vector = np.array(sub_df[param])
                    
                    for trial_index in range(len(sub_df)):
                        if trial_index==len(sub_df)-1:
                            color = 'k'
                            alpha = 1.0
                        else:
                            color = colors[trial_index%(len(colors))]
                            alpha = 0.5
                        if trial_index in labeled_trials:
                            plt.plot(xindex,param_vector[trial_index],marker='s',color=color,alpha=alpha,markersize=markersize)
                        else:
                            plt.plot(xindex,param_vector[trial_index],marker='s',color=color,alpha=alpha,label='trial %d'%trial_index,linestyle='none',markersize=markersize)
                            labeled_trials.append(trial_index)

                    #x = [xindex]*len(sub_df)
                    #plt.plot(x,sub_df[param],'ks',alpha=0.5)
                    xlabels.append('%s/%d'%(patient_abbreviation,session))
                    xindex = xindex + 1
                xindex = xindex + 1
                xlabels.append('')

            ax.set_xticks(range(xindex))
            ax.set_xticklabels(xlabels,rotation=90)
            intertrial_icc_string = str(['%0.2f'%k for k in it_iccs])
            ax.set_title('%s %s %s\nintertrial ICC %s\n intersession ICC %0.2f'%
                      (task, condition, rparam, intertrial_icc_string, row['icc_intersession']))
            ax.set_xlabel('subject/session')

            ax.set_ylabel(rparam.replace('_',' ').replace('MEAN','').replace(' per ','/'))
            #ax.legend()
            #fig.legend(loc='outside right upper')
            plt.tight_layout()
            fig.savefig(plot_filename,dpi=300)
            #plt.pause(0.001)


output_df = pd.DataFrame(output_df)
output_df.to_csv(os.path.join(output_folder,'icc_summary.csv'),index=False)
