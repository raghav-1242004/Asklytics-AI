"""
In-memory sample datasets for Asklytics AI.
Stores demo data purely in memory so NO files are written to disk or sample_data folder.
"""

IN_MEMORY_SAMPLES = {
    "healthcare": {
        "filename": "healthcare_patient_vitals.csv",
        "label": "Healthcare & Vitals",
        "csv": """patient_id,patient_age,gender,systolic_bp,diastolic_bp,heart_rate_bpm,blood_glucose_mgdl,admission_date,diagnosis,discharge_status
PT-1001,58,Male,142,88,78,135,2026-03-01,Type 2 Diabetes,Discharged Stable
PT-1002,42,Female,118,76,72,95,2026-03-02,Routine Checkup,Discharged Stable
PT-1003,67,Male,165,98,92,180,2026-03-03,Hypertension Crisis,Inpatient Observation
PT-1004,31,Female,110,70,68,88,2026-03-04,Acute Bronchitis,Discharged Stable
PT-1005,74,Female,150,92,84,162,2026-03-05,Congestive Heart Failure,Inpatient ICU
PT-1006,53,Male,138,85,76,144,2026-03-06,Type 2 Diabetes,Discharged Stable
PT-1007,29,Male,122,78,70,92,2026-03-07,Sports Fracture,Discharged Stable
PT-1008,61,Female,158,94,88,175,2026-03-08,Hypertensive Emergency,Inpatient Observation
PT-1009,47,Male,128,82,74,108,2026-03-09,Kidney Stones,Discharged Stable
PT-1010,82,Female,148,90,82,156,2026-03-10,Pneumonia,Inpatient Observation
PT-1011,36,Female,115,74,66,90,2026-03-11,Migraine Severe,Discharged Stable
PT-1012,50,Male,134,84,79,128,2026-03-12,Hypertension Stage 1,Discharged Stable
PT-1013,69,Male,162,96,90,192,2026-03-13,Type 2 Diabetes,Inpatient Observation
PT-1014,44,Female,120,78,71,98,2026-03-14,Routine Checkup,Discharged Stable
PT-1015,59,Male,146,89,83,148,2026-03-15,Cardiac Arrhythmia,Inpatient ICU"""
    },
    "finance": {
        "filename": "finance_loan_portfolio.csv",
        "label": "Finance & Loans",
        "csv": """loan_id,borrower_name,annual_income_usd,credit_score_fico,loan_amount_requested,interest_rate_apr,loan_term_months,debt_to_income_ratio,loan_purpose,approval_status
LN-8801,Sarah Jenkins,85000,745,25000,6.5,36,0.18,Debt Consolidation,Approved
LN-8802,Marcus Chen,120000,790,45000,5.8,48,0.14,Home Improvement,Approved
LN-8803,Elena Rodriguez,48000,610,15000,14.2,36,0.38,Emergency Medical,Approved Higher Rate
LN-8804,David Kim,32000,540,10000,18.5,24,0.45,Auto Repair,Rejected
LN-8805,Rachel Taylor,95000,720,30000,7.2,60,0.22,Small Business Startup,Approved
LN-8806,James Wilson,62000,680,18000,9.4,36,0.28,Debt Consolidation,Approved
LN-8807,Priya Patel,145000,815,60000,5.2,60,0.12,Real Estate Down Payment,Approved
LN-8808,Thomas Moore,41000,580,12000,16.0,36,0.42,Credit Card Refinance,Rejected
LN-8809,Aaliyah Johnson,78000,710,22000,7.9,48,0.25,Home Renovation,Approved
LN-8810,Brian Foster,53000,635,16000,12.5,36,0.34,Major Purchase,Approved
LN-8811,Lisa Anderson,110000,775,40000,6.1,48,0.16,Debt Consolidation,Approved
LN-8812,Carlos Gomez,39000,560,8500,17.8,24,0.44,Vehicle Purchase,Rejected
LN-8813,Emily White,88000,730,28000,6.9,36,0.20,Home Solar Installation,Approved
LN-8814,Kevin Martinez,67000,695,20000,8.5,48,0.26,Education Expenses,Approved
LN-8815,Hannah Scott,130000,805,50000,5.5,60,0.15,Debt Consolidation,Approved"""
    },
    "agriculture": {
        "filename": "agriculture_crop_harvest.csv",
        "label": "Agriculture & Crops",
        "csv": """plot_id,farmer_name,crop_variety,season,acreage_hectares,soil_type,soil_ph,fertilizer_applied_kg,rainfall_seasonal_mm,irrigation_system,harvest_yield_tons
PLT-201,Rajesh Kumar,Basmati Rice,Kharif,12.5,Clay Loam,6.8,450,1120,Canal Drip,58.4
PLT-202,Anita Sharma,Durum Wheat,Rabi,8.0,Sandy Loam,7.1,320,410,Sprinkler,36.8
PLT-203,Gurpreet Singh,Organic Maize,Kharif,15.0,Alluvial Soil,6.5,510,890,Furrow Flooding,62.1
PLT-204,Manoj Patel,Bt Cotton,Kharif,20.0,Black Cotton Soil,7.4,680,780,Drip Precision,44.2
PLT-205,Sunita Devi,Yellow Mustard,Rabi,6.5,Loamy Sand,7.0,240,290,Sprinkler,18.5
PLT-206,Vikram Rao,Sugarcane Co-0238,Annual,18.0,Clay Loam,6.9,850,1250,Drip Subsurface,142.0
PLT-207,Balwinder Kaur,Chickpeas Desi,Rabi,10.0,Sandy Loam,7.3,210,340,Rainfed Natural,22.4
PLT-208,Ramesh Yadav,Soybean JS-335,Kharif,14.0,Black Soil,6.7,420,950,Canal Flooding,38.6
PLT-209,Deepak Verma,Potato Kufri,Rabi,9.5,Alluvial Silt,6.4,590,380,Drip Precision,76.5
PLT-210,Kavita Gowda,Groundnut TMV-2,Kharif,11.0,Red Sandy Soil,6.6,310,720,Sprinkler,29.8
PLT-211,Suresh Reddy,Pearl Millet,Kharif,16.5,Arid Sandy,7.5,280,480,Rainfed Natural,31.2
PLT-212,Harpreet Singh,Basmati Rice,Kharif,13.0,Clay Loam,6.8,470,1150,Canal Drip,61.0"""
    },
    "hr": {
        "filename": "hr_employee_attrition.csv",
        "label": "Human Resources",
        "csv": """employee_id,full_name,department,job_role,monthly_salary_usd,years_at_company,performance_rating,overtime_frequency,attrition_status
EMP-0301,Alex Morgan,Engineering,Senior Backend Engineer,8500,4.5,4,Frequent,Stayed
EMP-0302,Samantha Reed,Sales,Enterprise Account Executive,7200,2.1,3,High,Left Company
EMP-0303,Jordan Miller,Product,Senior Product Manager,9800,5.2,5,Rare,Stayed
EMP-0304,Chloe Davis,Human Resources,HR Business Partner,6100,1.8,3,None,Left Company
EMP-0305,Nathan Hughes,Marketing,Growth Marketing Lead,7400,3.4,4,Medium,Stayed
EMP-0306,Grace Liu,Finance,Senior Financial Analyst,7900,4.0,4,Frequent,Left Company
EMP-0307,Brandon Scott,Customer Support,Support Team Lead,5200,3.8,4,Medium,Stayed
EMP-0308,Zoe Washington,Engineering,Frontend Engineer,6800,1.2,3,High,Left Company
EMP-0309,Lucas Wright,Design,Lead UI/UX Designer,8200,4.8,5,Rare,Stayed
EMP-0310,Megan Bennett,Sales,SDR Representative,4500,0.9,3,Frequent,Left Company
EMP-0311,Ethan Campbell,Operations,Logistics Coordinator,5400,2.6,3,None,Stayed
EMP-0312,Olivia Foster,Engineering,DevOps Infrastructure Architect,10500,6.1,5,Rare,Stayed
EMP-0313,Tyler Simmons,Marketing,Content Strategist,5800,2.0,3,Medium,Stayed
EMP-0314,Hannah Price,Customer Support,Customer Success Specialist,4800,1.5,4,High,Left Company
EMP-0315,Dylan Ward,Product,Associate Product Manager,6500,2.2,4,None,Stayed"""
    },
    "wildlife": {
        "filename": "wildlife_gps_tracking.csv",
        "label": "Wildlife Conservation / Uncommon",
        "csv": """animal_tag_id,species_scientific_name,collar_serial_no,latitude_deg,longitude_deg,altitude_meters,ambient_temperature_c,battery_pct,movement_speed_kmh,habitat_biome
WL-901,Panthera leo,CLR-7711,-2.3333,34.8333,1620,28.4,94,4.2,Savannah Grassland
WL-902,Loxodonta africana,CLR-7712,-2.3450,34.8510,1580,29.1,88,3.1,Acacia Woodland
WL-903,Panthera pardus,CLR-7713,-2.3210,34.8210,1650,26.5,79,8.5,Riparian Forest
WL-904,Diceros bicornis,CLR-7714,-2.3680,34.8720,1540,31.0,65,1.8,Shrubland Scrub
WL-905,Acinonyx jubatus,CLR-7715,-2.3150,34.8050,1610,27.8,82,24.6,Open Plains
WL-906,Giraffa camelopardalis,CLR-7716,-2.3520,34.8630,1590,30.2,71,5.4,Acacia Woodland
WL-907,Panthera leo,CLR-7717,-2.3380,34.8420,1615,28.9,90,0.8,Savannah Grassland
WL-908,Syncerus caffer,CLR-7718,-2.3590,34.8810,1530,32.4,58,2.7,Riverine Wetland
WL-909,Loxodonta africana,CLR-7719,-2.3410,34.8480,1585,29.5,85,2.9,Acacia Woodland
WL-910,Crocuta crocuta,CLR-7720,-2.3290,34.8290,1630,27.1,76,7.2,Open Plains
WL-911,Panthera pardus,CLR-7721,-2.3190,34.8180,1660,25.8,74,1.2,Rocky Kopjes
WL-912,Acinonyx jubatus,CLR-7722,-2.3110,34.7990,1605,28.0,81,18.2,Open Plains"""
    }
}

