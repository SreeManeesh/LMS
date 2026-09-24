import frappe

def run():
    print("=== BANKING LESSONS ===")
    banking_lessons = frappe.get_all("Course Lesson", filters={"title": ["like", "%Banking%"]}, fields=["name", "title", "course", "chapter", "parent_lesson", "body", "content"])
    for l in banking_lessons:
        print(f"Name: {l.name} | Course: {l.course} | Content is set: {bool(l.content)} | Body: {l.body}")

    print("\n=== COURSES ===")
    courses = frappe.get_all("LMS Course", fields=["name", "title"])
    for c in courses:
        print(c)

    print("\n=== CHAPTERS IN a-guide-to-frappe-learning ===")
    ch1 = frappe.get_all("Course Chapter", filters={"course": "a-guide-to-frappe-learning"}, fields=["name", "title"])
    for ch in ch1:
        doc = frappe.get_doc("Course Chapter", ch.name)
        print(f"Chapter: {doc.name} - {doc.title}")
        for r in doc.lessons:
            l_doc = frappe.get_doc("Course Lesson", r.lesson)
            print(f"    Lesson: {l_doc.name} | Title: {l_doc.title} | Parent: {l_doc.parent_lesson} | Body: {l_doc.body[:50] if l_doc.body else 'None'}")
