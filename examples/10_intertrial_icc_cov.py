import letsgo as lg
import config as cfg
import pandas as pd
import numpy as np
import sys,os
import pingouin as pg
from matplotlib import pyplot as plt
from letsgo import plot_configuration_manuscript as pcfg
pcfg.setup()

"""This script gets all of the available parameters (aggregated dependent
variables) from a set of recordings (everything located below cfg.data_root),
and stores them all in a single CSV file, if necessary, and then illustrates
how to use pandas to calculate ICC and COV for trials within the same session."""

summary_df_fn = os.path.join(cfg.summary_folder,'summary.csv')

try:
    df = pd.read_csv(summary_df_fn)
except FileNotFoundError:
    datasets = lg.get_all_datasets(cfg.data_root)

    rows = []

    # make a huge dataframe with dataset info (patient, task, session, trial, and all params)
    count = 0
    for ds in datasets:
        print(count,ds.dataset_location)
        d = ds.get_aggregated_params()
        rows.append(d)
        count+=1

    df = pd.DataFrame(rows)

    os.makedirs(cfg.summary_folder,exist_ok=True)

    df.to_csv(outfn,index=False)


# get the columns of df that are numerical
params = []
for col in df.columns:
    if col in ['session']:
        continue
    dtype = df[col].dtype
    if dtype in ['float64','int64']:
        params.append(col)
        
tasks = df['task'].unique()
patient_codes = df['patient_code'].unique()
conditions = df['condition'].unique()
sessions = df['session'].unique()

# iterate through all subject/session/condition/task combinations
# to see which ones have a minimum of 2 trials
boxplot_folder = os.path.join(cfg.figure_folder,'icc_box_plots')
os.makedirs(boxplot_folder,exist_ok=True)

rows = []
fig = plt.figure()
ax = fig.subplots()

for task in tasks:
    for condition in conditions:
        # calculate ICCs separately for each task-condition combination
        counter = {}
        icc_df_all_trials = []
        for patient_code in patient_codes:
            for session in sessions:
                subdf = df[(df['task']==task) &
                           (df['condition']==condition) &
                           (df['session']==session) &
                           (df['patient_code']==patient_code)].copy()
                n_trials = len(subdf)
                counter[(patient_code,session)] = n_trials
                subdf['trial'] = np.arange(n_trials)
                subdf['n_trials'] = [n_trials]*n_trials
                icc_df_all_trials.append(subdf)

        icc_df_all_trials = pd.concat(icc_df_all_trials)
        icc_df_all_trials = icc_df_all_trials[icc_df_all_trials['n_trials']>=2]
        min_trials = np.min(icc_df_all_trials['n_trials'])
        icc_df_all_trials = icc_df_all_trials[icc_df_all_trials['trial']<min_trials]

        patient_code = list(icc_df_all_trials['patient_code'])
        patient_abbreviation = [k.replace('NeuroSleep','NS').replace('_','') for k in patient_code]
        icc_df_all_trials['patient_abbreviation'] = patient_abbreviation

        icc_df_trial_average = []
        for patient_code in patient_codes:
            for session in sessions:
                temp = icc_df_all_trials[(icc_df_all_trials['session']==session) &
                                         (icc_df_all_trials['patient_code']==patient_code)].copy()
                out = {}
                out['patient_code'] = patient_code
                out['session'] = session
                for param in params:
                    out[param] = np.mean(temp[param])
                icc_df_trial_average.append(out)

        icc_df_trial_average = pd.DataFrame(icc_df_trial_average)
        
        for param in params:
            try:
                icc_results_intertrial = pg.intraclass_corr(data=icc_df_all_trials,
                                                            targets='patient_code',
                                                            raters='trial',
                                                            ratings=param)
            
                icc_results_intersession = pg.intraclass_corr(data=icc_df_trial_average,
                                                              targets='patient_code',
                                                              raters='session',
                                                              ratings=param)
            
                # see comment in https://github.com/raphaelvallat/pingouin/issues/485 suggesting
                # that ICC2 (what we want for reliability testing) is called 'ICC(A,1)'
                icc2_intertrial = icc_results_intertrial[icc_results_intertrial['Type']=='ICC(A,1)']
                icc2_intersession = icc_results_intersession[icc_results_intersession['Type']=='ICC(A,1)']
                result_intertrial = float(icc2_intertrial['ICC'].iloc[0])
                result_intersession = float(icc2_intersession['ICC'].iloc[0])
            except (ValueError,AssertionError) as e:
                result_intertrial = e
                result_intersession = e
                continue

            patient_codes = icc_df_all_trials['patient_code'].unique()
            sessions = icc_df_all_trials['session'].unique()
            param_tag = '_'.join(param.replace('(','').replace(')','').replace(',','').replace("'","").replace('//','_per_').split())
            
            ax.clear()
            icc_df_all_trials.boxplot(column=param, by=['patient_abbreviation', 'session'], rot=90, ax=ax)
            plt.tight_layout()
            plt.suptitle('%s, intertrial %0.2f, intersession %0.2f'%(task, result_intertrial,
                                                                 result_intersession))


            boxplot_filename = os.path.join(boxplot_folder,'%s.png'%param_tag)
            fig.savefig(boxplot_filename)

            row = [task, condition, param_tag, min_trials, result_intertrial, result_intersession]
            rows.append(row)

            #plt.pause(0.01)

        cols = ['task','condition','param','n_trials','icc_intertrial','icc_intersession']
        output_df = pd.DataFrame(rows,columns=cols)
        output_df.to_csv(os.path.join(cfg.summary_folder,'icc_results.csv'),index=False)
            

    
