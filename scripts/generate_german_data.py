import pandas as pd
import numpy as np
from faker import Faker
import os

# Initialize Faker with German locale
fake = Faker('de_DE')
np.random.seed(42)

def generate_data(n=20000):
    print(f"Generating {n} rows of synthetic German E-commerce data...")
    data = []
    
    for _ in range(n):
        # 1. User Features
        profile = fake.profile()
        
        # --- LOGIC FIX: Force 30% of users to be Bavarian ---
        # We overwrite the random city to ensure we have enough signal for the model.
        if np.random.random() < 0.30:
            is_bavaria = 1
            city = 'München' # Force a Bavarian city
        else:
            is_bavaria = 0
            city = profile['residence'] # Keep the random city
            
        age = np.random.randint(18, 70)
        
        # Past Behavior
        recency = np.random.randint(1, 365) 
        frequency = np.random.randint(1, 20) 
        monetary = np.random.randint(50, 2000) 
        
        # 2. Treatment Assignment (50/50 Split)
        treatment = np.random.choice([0, 1], p=[0.5, 0.5])
        
        # 3. Causal Logic (The "Hidden Rules")
        base_prob = 0.05 
        uplift = 0.0     
        
        if frequency > 10:
            # Segment 1: Loyal Customers (Sure Things)
            base_prob += 0.80 
            uplift = 0.02
        elif is_bavaria and age < 30:
            # Segment 2: Young Bavarians (Persuadables) - TARGET
            # Now that we forced 30% is_bavaria, this segment will be large.
            base_prob += 0.10
            uplift = 0.50 
        elif recency > 300:
            # Segment 3: Lost Causes
            base_prob = 0.01
            uplift = 0.0
            
        # Calculate Probability
        prob_buy = base_prob + (uplift if treatment == 1 else 0)
        prob_buy = min(max(prob_buy, 0), 1)
        
        # Simulate Outcome
        conversion = np.random.choice([0, 1], p=[1-prob_buy, prob_buy])
        
        # Calculate Spend
        spend = 0
        if conversion == 1:
            avg_ticket = np.random.normal(100, 20)
            spend = avg_ticket * 0.8 if treatment == 1 else avg_ticket
            spend = round(spend, 2)

        data.append({
            'user_id': fake.uuid4(),
            'name': profile['name'],
            'city': city,
            'is_bavaria': is_bavaria,
            'age': age,
            'recency_days': recency,
            'history_orders': frequency,
            'history_value_eur': monetary,
            'treatment_group': treatment,
            'conversion': conversion,
            'spend_eur': spend
        })
        
    return pd.DataFrame(data)

if __name__ == "__main__":
    # Ensure correct path to the data folder
    output_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'german_retail_data.csv')
    
    df = generate_data(n=20000)
    df.to_csv(output_path, index=False)
    print(f"✅ Success! Data saved to: {output_path}")