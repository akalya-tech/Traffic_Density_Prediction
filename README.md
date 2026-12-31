#  TRAFFIX – Smart Traffic Intelligence System

### AI & Machine Learning Based Traffic Density Prediction and Congestion Monitoring

TRAFFIX is an intelligent traffic monitoring web application developed using Python, Streamlit and Machine Learning. It analyzes historical traffic data, predicts future vehicle volume, monitors traffic density and identifies peak traffic hours to support smarter traffic management.

##  Live Demo

**Live Application:** https://trafficdensityprediction-jur3ghjhrvk4zvnrhxu4wc.streamlit.app/

##  Features

###  1. Dashboard
- Displays overall traffic statistics.
- Provides traffic density insights.
- Visualizes traffic patterns and important metrics.

###  2. Traffic Density Predictor
- Predicts vehicle volume using a trained Random Forest model.
- Estimates traffic density based on predicted vehicle count.
- Helps identify different traffic conditions.

###  3. Vehicle Detection
- Uses YOLOv8 for vehicle detection.
- Identifies vehicles from supported image and video inputs.
- Provides vehicle counting and detection visualization.

###  4. Peak Hour Analysis
- Analyzes traffic volume throughout the day.
- Identifies peak traffic hours.
- Displays traffic trends using visual charts.

###  5. Future Traffic Prediction
- Forecasts upcoming traffic volume.
- Allows users to select forecast duration.
- Considers weather conditions and holidays.
- Displays predicted vehicle counts and density.

###  6. Location Monitoring
- Provides a traffic location monitoring interface.
- Supports configured traffic locations.

### 📑 7. Traffic Reports
- Displays traffic analysis reports.
- Helps users review traffic statistics and prediction results.

###  8. User Authentication
- Secure user registration and login.
- Email OTP verification.
- Password hashing.
- Forgot-password functionality.
- Optional Google Authenticator security.

##  Machine Learning

TRAFFIX uses the **Random Forest Regression algorithm** to predict traffic volume.

**Dataset:** Metro Interstate Traffic Volume Dataset

### Data Preprocessing
- Handling missing values.
- Date and time conversion.
- Extracting hour, day, month and day of the week.
- Encoding categorical weather and holiday features.
- Chronological 80:20 training and testing split.

### Model Performance

| Evaluation Metric | Result |
|---|---:|
| MAE | 271.95 |
| RMSE | 485.60 |
| R² Score | 0.9391 |

The model achieved an R² score of 0.9391, explaining approximately 93.91% of the variance in the test dataset.

##  Technologies Used

| Technology | Purpose |
|---|---|
| Python | Core programming |
| Streamlit | Web application |
| Scikit-learn | Machine Learning |
| Random Forest | Traffic volume prediction |
| YOLOv8 | Vehicle detection |
| Pandas & NumPy | Data processing |
| Matplotlib & Seaborn | Data visualization |
| Plotly | Interactive charts |
| TiDB Cloud | Database management |
| Joblib | Model saving and loading |
| Git & GitHub | Version control |

##  Project Structure

```text
Traffic_Density_Prediction/
│
├── app.py
├── train_model.py
├── auth.py
├── login.py
├── email_service.py
├── db_connection.py
├── location_store.py
├── report_builder.py
├── settings_store.py
├── security_settings.py
├── totp_service.py
│
├── dataset/
│   └── Metro_Interstate_Traffic_Volume.csv
│
├── models/
│   └── traffic_model_compressed.pkl
│
├── assets/
│   └── logo.jpg
│
├── requirements.txt
└── README.md
```

##  Installation and Setup

**1. Clone the repository**

```bash
git clone https://github.com/akalya-tech/Traffic_Density_Prediction.git
```

**2. Navigate to the project folder**

```bash
cd Traffic_Density_Prediction
```

**3. Install the required libraries**

```bash
pip install -r requirements.txt
```

**4. Configure the application**

Create `.streamlit/secrets.toml` and add your required database, email and OTP configuration. Keep all credentials private.

**5. Run the application**

```bash
streamlit run app.py
```

##  Model Training

To train the Random Forest model again, execute:

```bash
python train_model.py
```

The trained model is saved automatically at:

`models/traffic_model_compressed.pkl`

Use compatible scikit-learn versions for training and deployment.

##  Deployment

The application is deployed using **Streamlit Community Cloud**.

- GitHub – Source code and model storage.
- Streamlit Cloud – Application hosting.
- TiDB Cloud – Database connectivity.
- Streamlit Secrets – Secure configuration management.

##  Future Enhancements

- Real-time CCTV camera integration.
- Automatic vehicle counting.
- GPS-based traffic monitoring.
- Location-specific traffic prediction.
- Automated congestion alerts.
- Advanced traffic forecasting.
- Smart traffic signal integration.


**Project Domain:** Artificial Intelligence and Machine Learning

---

⭐ **TRAFFIX – Making Traffic Monitoring Smarter with AI & Machine Learning.** 🚦
