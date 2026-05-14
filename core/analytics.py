import pandas as pd
import os
from config import ATTENDANCE_FILE, ATTENDANCE_DIR
from openpyxl import load_workbook
from openpyxl.chart import BarChart, Reference

def generate_excel_report():

    if not os.path.exists(ATTENDANCE_FILE):
        print("No attendance data found.")
        return

    df = pd.read_csv(ATTENDANCE_FILE)

    if df.empty:
        print("Attendance file is empty.")
        return

    # 🔹 Create Summary: Total Present Count per Student
    summary = df.groupby(["Roll No", "Name"]).size().reset_index(name="Total Present")

    excel_path = os.path.join(ATTENDANCE_DIR, "Attendance_Report.xlsx")

    # Save to Excel
    with pd.ExcelWriter(excel_path, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name="Raw_Data", index=False)
        summary.to_excel(writer, sheet_name="Summary", index=False)

    # 🔹 Load Workbook to Add Chart
    wb = load_workbook(excel_path)
    ws = wb["Summary"]

    chart = BarChart()
    chart.title = "Attendance Summary"
    chart.x_axis.title = "Students"
    chart.y_axis.title = "Total Present Days"

    data = Reference(ws, min_col=3, min_row=1, max_row=ws.max_row)
    categories = Reference(ws, min_col=2, min_row=2, max_row=ws.max_row)

    chart.add_data(data, titles_from_data=True)
    chart.set_categories(categories)

    ws.add_chart(chart, "E5")

    wb.save(excel_path)

    print("Excel report with chart generated successfully.")