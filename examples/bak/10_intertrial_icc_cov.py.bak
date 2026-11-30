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
    # we're only going to include MEAN values from the distributional_aggregated parameters
    if col.find('MEAN')==-1:
        continue
    # skip the session column:
    if col in ['session']:
        continue

    # check if the column's dtype is numeric, and use the param if it is:
    dtype = df[col].dtype
    if dtype in ['float64','int64']:
        params.append(col)
        
# get unique tasks, patient_codes, conditions, and sessions
tasks = df['task'].unique()
patient_codes = df['patient_code'].unique()
conditions = df['condition'].unique()
sessions = df['session'].unique()

# add an abbreviation column
df['patient_abbreviation'] = [k.replace('NeuroSleep','NS').replace('_','') for k in df['patient_code']]

# make a folder for storing boxplots
boxplot_folder = os.path.join(cfg.figure_folder,'icc_box_plots')
os.makedirs(boxplot_folder,exist_ok=True)

# make a folder for storing subset dataframes for sanity checking
output_dataframe_folder = os.path.join(cfg.summary_folder,'dataframes_for_icc')
os.makedirs(output_dataframe_folder,exist_ok=True)

# iterate through all subject/session/condition/task combinations
# to see which ones have a minimum of 2 trials
output_df_rows = []

fig = plt.figure()
ax = fig.subplots()

for task in tasks:
    for condition in conditions:
        # first, let's filter df by patient_code and session and count
        # count the number of trials and record this in df; this will
        # allow us to filter by number of trials
        
        counter = {}
        icc_df_all_trials = []
        for patient_code in patient_codes:
            for session in sessions:
                # extract the portion of the dataframe containing this
                # task, condition, session, and patient code
                subdf = df[(df['task']==task) &
                           (df['condition']==condition) &
                           (df['session']==session) &
                           (df['patient_code']==patient_code)].copy()
                # because we're now dealing with just one combination
                # of task, condition, session, and patient, we can determine
                # the number of trials, and then add both n_trials and a
                # trial index
                n_trials = len(subdf)
                counter[(patient_code,session)] = n_trials
                subdf['trial'] = np.arange(n_trials)
                subdf['n_trials'] = [n_trials]*n_trials

                # add this subdf to the list; we'll later concatenate that
                # list into a single dataframe
                icc_df_all_trials.append(subdf)

        icc_df_all_trials = pd.concat(icc_df_all_trials)
        # remove any rows with fewer than 2 trials
        icc_df_all_trials = icc_df_all_trials[icc_df_all_trials['n_trials']>=2]

        # determine the minimum number of trials available for this task-condition
        min_trials = np.min(icc_df_all_trials['n_trials'])

        # remove any trials whose index is above min_trials
        icc_df_all_trials = icc_df_all_trials[icc_df_all_trials['trial']<min_trials]

        # now, create a separate dataframe where the params from multiple trials are
        # averaged together, so that each session has a single value; this will allow
        # us to test inter-session reliability
        icc_df_trial_average = []
        for patient_code in patient_codes:
            for session in sessions:
                temp = icc_df_all_trials[(icc_df_all_trials['session']==session) &
                                         (icc_df_all_trials['patient_code']==patient_code)].copy()
                out = {}
                out['patient_code'] = patient_code
                out['session'] = session
                out['task'] = task
                out['condition'] = condition
                for param in params:
                    out[param] = np.nanmean(temp[param])
                icc_df_trial_average.append(out)

        icc_df_trial_average = pd.DataFrame(icc_df_trial_average)
        
        for param in params:
            results_intertrial = []
            try:
                # see comment in https://github.com/raphaelvallat/pingouin/issues/485 suggesting
                # that ICC2 (what we want for reliability testing) is called 'ICC(A,1)'
                for session in sessions:
                    icc_results_intertrial = pg.intraclass_corr(data=icc_df_all_trials[icc_df_all_trials['session']==session],
                                                                targets='patient_code',
                                                                raters='trial',
                                                                ratings=param)
                    icc2_intertrial = icc_results_intertrial[icc_results_intertrial['Type']=='ICC(A,1)']
                    result_intertrial = float(icc2_intertrial['ICC'].iloc[0])
                    results_intertrial.append(result_intertrial)
            
                icc_results_intersession = pg.intraclass_corr(data=icc_df_trial_average,
                                                              targets='patient_code',
                                                              raters='session',
                                                              ratings=param)
                icc2_intersession = icc_results_intersession[icc_results_intersession['Type']=='ICC(A,1)']
                result_intersession = float(icc2_intersession['ICC'].iloc[0])
            
            except (ValueError,AssertionError) as e:
                result_intertrial = e
                result_intersession = e
                print(e)
                print(param)
                #sys.exit()
                continue

            patient_codes = icc_df_all_trials['patient_code'].unique()
            sessions = icc_df_all_trials['session'].unique()
            param_tag = '_'.join(param.replace('(','').replace(')','').replace(',','').replace("'","").replace('/','_per_').split())
            
            ax.clear()
            icc_df_all_trials.boxplot(column=param, by=['patient_abbreviation', 'session'], rot=90, ax=ax)
            plt.tight_layout()
            plt.suptitle('%s, %s, intertrial %s, intersession %0.2f'%(task, condition, ['%0.2f'%r for r in results_intertrial],
                                                                      result_intersession))


            boxplot_filename = os.path.join(boxplot_folder,'%s_%s_%s.png'%(task,condition,param_tag))
            fig.savefig(boxplot_filename)

            row = [task, condition, param_tag, min_trials,result_intersession] + results_intertrial
            output_df_rows.append(row)

            plt.pause(0.01)

            cols = ['task','condition','param','n_trials','icc_intersession']+['icc_intertrial_session_%02d'%s for s in sessions]
            output_df = pd.DataFrame(output_df_rows,columns=cols)
            output_df.to_csv(os.path.join(cfg.summary_folder,'icc_results.csv'),index=False)

    
