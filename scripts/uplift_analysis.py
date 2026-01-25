import sys
import os

# --- THE FIX: Point Python to the correct library folder ---
sys.path.append("/home/airflow/.local/lib/python3.8/site-packages")
# -----------------------------------------------------------

import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sqlalchemy import create_engine

def run_uplift_model():
    print("--- 1. Connecting to Data Warehouse ---")
    # Connect to the Postgres database using the internal docker name 'postgres'
    # This allows pandas to read directly from your Data Warehouse
    db_connection_str = 'postgresql+psycopg2://airflow:airflow@postgres/airflow'
    db_connection = create_engine(db_connection_str)
    
    # Read the clean data from our dbt view
    try:
        df = pd.read_sql("SELECT * FROM stg_german_retail", db_connection)
        print(f"✅ Loaded {len(df)} customers from stg_german_retail.")
    except Exception as e:
        print(f"❌ Error loading data: {e}")
        return

    # --- 2. Feature Selection ---
    # We select the features that help predict buying behavior
    # Note: We include 'age' now, which was added in the dbt step
    feature_cols = ['recency_days', 'history_orders', 'history_value_eur', 'is_bavaria', 'age']
    target_col = 'has_converted'
    
    X = df[feature_cols]
    y = df[target_col]
    treatment = df['treatment_group'] # 0 = Control, 1 = Treatment

    print("\n--- 3. Splitting Data (Train vs Test) ---")
    # CRITICAL STEP: We split data BEFORE training to prevent "Data Leakage".
    # stratify=treatment ensures we have a balanced mix of coupons in both sets.
    X_train, X_test, y_train, y_test, treat_train, treat_test = train_test_split(
        X, y, treatment, test_size=0.2, random_state=42, stratify=treatment
    )
    
    print(f"Training set: {len(X_train)} rows (Used for learning).")
    print(f"Test set:     {len(X_test)} rows (Locked away for evaluation).")

    print("\n--- 4. Training the T-Learner (Two Models) ---")
    
    # We separate the TRAINING data into Treatment and Control
    idx_treat_train = (treat_train == 1)
    idx_ctrl_train = (treat_train == 0)
    
    # MODEL A: Control Group (The "Baseline" Behavior)
    # Learns: "How do people behave normally?"
    print("Training Model A (Control)...")
    model_ctrl = RandomForestClassifier(n_estimators=100, max_depth=5, random_state=42)
    model_ctrl.fit(X_train[idx_ctrl_train], y_train[idx_ctrl_train])
    
    # MODEL B: Treatment Group (The "Motivated" Behavior)
    # Learns: "How do people behave with a coupon?"
    print("Training Model B (Treatment)...")
    model_treat = RandomForestClassifier(n_estimators=100, max_depth=5, random_state=42)
    model_treat.fit(X_train[idx_treat_train], y_train[idx_treat_train])

    print("\n--- 5. Predicting Uplift (on UNSEEN Test Data) ---")
    # Now we bring out the 4,000 customers the model has NEVER seen.
    # We ask: "How much would a coupon change THEIR behavior?"
    
    # Predict Probability if ignored (P_ctrl)
    pred_ctrl_test = model_ctrl.predict_proba(X_test)[:, 1]
    
    # Predict Probability if treated (P_treat)
    pred_treat_test = model_treat.predict_proba(X_test)[:, 1]
    
    # Uplift = P(Buy|Treat) - P(Buy|Control)
    uplift_score = pred_treat_test - pred_ctrl_test
    
    # --- 6. Analysis: Did it work? ---
    # We recombine the features with the results to analyze segments
    results_df = X_test.copy()
    results_df['uplift_score'] = uplift_score
    
    # Define our target segment (Sophie's group)
    results_df['segment'] = np.where(
        (results_df['is_bavaria'] == 1) & (results_df['age'] < 30), 
        'Young Bavarian', 
        'Others'
    )
    
    print("\n--- FINAL RESULTS: Uplift by Segment ---")
    print("uplift_score = The increase in purchase probability caused by the coupon.")
    
    final_analysis = results_df.groupby('segment')['uplift_score'].mean().reset_index()
    print(final_analysis)
    
    # Automated Logic Check
    bavarian_uplift = final_analysis.loc[final_analysis['segment'] == 'Young Bavarian', 'uplift_score'].values[0]
    other_uplift = final_analysis.loc[final_analysis['segment'] == 'Others', 'uplift_score'].values[0]
    
    print("-" * 30)
    if bavarian_uplift > other_uplift * 2:
        print(f"✅ SUCCESS: The model confirms 'Young Bavarians' are {round(bavarian_uplift/other_uplift, 1)}x more persuadable!")
    else:
        print("❌ WARNING: The signal is weak. Check the data generation.")

if __name__ == "__main__":
    run_uplift_model()