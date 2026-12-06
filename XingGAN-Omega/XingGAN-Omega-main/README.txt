Supplementary files for:
XingGAN-Omega: Reconstructing Hidden Body Parts via Penalized Risk Minimization with a Frozen Generator
Naga Mahendra S., Ashok Kumar P. M.*, Koteswara Rao M., Lakshmi Harika P., Jeevan Babu Maddala, and S. Raghavendran S.
*Corresponding author: pmashokk@kluniversity.in

All numbers in the paper come from the test run in notebooks/xinggan-omega-test-deepfashion.ipynb
(1,178 test pairs, one NVIDIA Tesla T4 GPU on Kaggle).

notebooks/
  xinggan-omega-train-deepfashion.ipynb  Training notebook with saved outputs: dataset discovery, keypoint estimation
                                         (YOLOv8m-pose), pair construction, base XingGAN training (3 h), and training
                                         of the three Omega variants (full, no_prior, no_vis; 8,000 steps each).
  xinggan-omega-test-deepfashion.ipynb   Test notebook with saved outputs: all metrics, objective checks, Tables 1-4,
                                         figures, graphs, and timing.

results/test/      (from the test notebook - these are the values reported in the paper)
  main_results.csv               every metric for every method and source condition (Table S1)
  objective_check.csv            automatic objective checks (Table S2)
  speed.csv                      inference time per image (Table S4)
  table1..table4_*.csv           paper Tables 2, 4, 5 and 3 (notebook numbering 1-4), also in results_tables.xlsx
  run_time_report.csv            run time of each notebook stage

results/train/     (from the training notebook)
  validation_summary.csv         best validation score of each Omega variant (Table S3)
  base_train_log.csv             base XingGAN training losses every 100 steps
  train_log_*.csv, val_log_*.csv Omega training losses and validation scores per variant
  run_time_report.csv            run time of each training stage

figures/
  fig_*.pdf, graph_*.pdf         paper and supplementary figures in vector format
  graph_training_curves.png      training curves (Figure S7)

Notes
- The official XingGAN code (https://github.com/Ha0Tang/XingGAN) is licensed CC BY-NC-SA 4.0 and is downloaded by the notebooks.
- DeepFashion-MultiModal must be obtained from its authors; it is not redistributed here.
- Trained weights (base generator and Omega variants, about 700 MB) are available from the code repository.
