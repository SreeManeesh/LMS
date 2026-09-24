import frappe

def check_data():
    tables = [
        "LMS Course",
        "Course Chapter",
        "Course Lesson",
        "LMS Quiz",
        "LMS Question",
        "LMS Enrollment",
        "LMS Course Review",
        "LMS Course Progress",
        "User"
    ]
    
    results = {}
    for table in tables:
        try:
            count = frappe.db.count(table)
            results[table] = count
        except Exception:
            pass
            
    print("=== DEMO DATA SUMMARY ===")
    for table, count in results.items():
        print(f"{table}: {count}")
    print("=========================")
