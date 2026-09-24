import frappe

def run():
    print("Checking courses...")
    courses = frappe.get_all("LMS Course", fields=["name", "title"])
    print("Courses found:", courses)

    # We want to support both:
    # 1. 'Data Privacy Basics' (as named in the user prompt and module header)
    # 2. Or if 'a-guide-to-frappe-learning' exists, attach there too or create 'data-privacy-basics'

    # Check if 'Data Privacy Basics' exists
    course = None
    for c in courses:
        if "data privacy" in c.title.lower() or "privacy" in c.title.lower():
            course = frappe.get_doc("LMS Course", c.name)
            break

    if not course:
        # Create Data Privacy Basics course
        print("Creating Data Privacy Basics course...")
        # Get an instructor
        instructor_user = frappe.db.get_value("User", {"name": ["in", ["Administrator", "maneesh@gmail.com"]]}, "name") or "Administrator"
        course = frappe.get_doc({
            "doctype": "LMS Course",
            "title": "Data Privacy Basics",
            "status": "Approved",
            "published": 1,
            "description": "Learn the fundamentals of personal data privacy, tracking, and digital security in everyday life.",
            "short_introduction": "Master data privacy in banking, payments, web browsing, and mobile apps.",
            "instructors": [{"instructor": instructor_user}]
        })
        course.insert(ignore_permissions=True)
        frappe.db.commit()
        print(f"Created course: {course.name}")

    # Ensure Chapter 1: Fundamentals of Privacy
    chapter_title = "Fundamentals of Privacy"
    chapter = None
    existing_chapters = frappe.get_all("Course Chapter", filters={"course": course.name}, fields=["name", "title"])
    for ch in existing_chapters:
        if chapter_title.lower() in ch.title.lower():
            chapter = frappe.get_doc("Course Chapter", ch.name)
            break

    if not chapter:
        print(f"Creating Chapter: {chapter_title}...")
        chapter = frappe.get_doc({
            "doctype": "Course Chapter",
            "course": course.name,
            "title": chapter_title
        })
        chapter.insert(ignore_permissions=True)
        frappe.db.commit()
        print(f"Created chapter: {chapter.name}")

    # Ensure Lesson 1.5: Privacy in Everyday Life
    lesson_title = "1.5 Privacy in Everyday Life"
    parent_lesson = None
    existing_lessons = frappe.get_all("Course Lesson", filters={"chapter": chapter.name}, fields=["name", "title"])
    for l in existing_lessons:
        if "privacy in everyday life" in l.title.lower() or "1.5" in l.title:
            parent_lesson = frappe.get_doc("Course Lesson", l.name)
            break

    if not parent_lesson:
        print(f"Creating Parent Lesson: {lesson_title}...")
        parent_lesson = frappe.get_doc({
            "doctype": "Course Lesson",
            "chapter": chapter.name,
            "course": course.name,
            "title": lesson_title,
            "include_in_preview": 1,
            "body": "This lesson covers real-world data privacy across banking, payments, communication, and devices."
        })
        parent_lesson.insert(ignore_permissions=True)
        
        # Add to chapter lessons
        chapter.append("lessons", {"lesson": parent_lesson.name})
        chapter.save(ignore_permissions=True)
        frappe.db.commit()
        print(f"Created parent lesson: {parent_lesson.name}")

    # Ensure Unit 1.5.4: Banking & Digital Payments
    unit_title = "1.5.4 Banking & Digital Payments"
    interactive_body = '{{ Interactive("/assets/lms/frontend/modules/unit_1_5_4_banking.html") }}'

    unit_lesson = None
    for l in existing_lessons:
        if "1.5.4" in l.title or "banking & digital payments" in l.title.lower():
            unit_lesson = frappe.get_doc("Course Lesson", l.name)
            break

    if unit_lesson:
        print(f"Updating existing unit lesson: {unit_lesson.name}...")
        unit_lesson.title = unit_title
        unit_lesson.parent_lesson = parent_lesson.name
        unit_lesson.chapter = chapter.name
        unit_lesson.course = course.name
        unit_lesson.body = interactive_body
        unit_lesson.content = None
        unit_lesson.include_in_preview = 1
        unit_lesson.save(ignore_permissions=True)
    else:
        print(f"Creating unit lesson: {unit_title}...")
        unit_lesson = frappe.get_doc({
            "doctype": "Course Lesson",
            "chapter": chapter.name,
            "course": course.name,
            "parent_lesson": parent_lesson.name,
            "title": unit_title,
            "include_in_preview": 1,
            "body": interactive_body,
            "content": None
        })
        unit_lesson.insert(ignore_permissions=True)

        # Add to chapter lessons if not already present
        lesson_refs = [row.lesson for row in chapter.lessons]
        if unit_lesson.name not in lesson_refs:
            chapter.append("lessons", {"lesson": unit_lesson.name})
            chapter.save(ignore_permissions=True)

    frappe.db.commit()
    print(f"Unit 1.5.4 successfully configured! Unit doc: {unit_lesson.name}, Course: {course.name}, Chapter: {chapter.name}")

    # Auto-enroll Administrator / current user in the course so progress tracking works seamlessly
    for user_email in ["Administrator", "maneesh@gmail.com"]:
        if frappe.db.exists("User", user_email):
            if not frappe.db.exists("LMS Enrollment", {"course": course.name, "member": user_email}):
                enrollment = frappe.get_doc({
                    "doctype": "LMS Enrollment",
                    "course": course.name,
                    "member": user_email
                })
                enrollment.insert(ignore_permissions=True)
                frappe.db.commit()
                print(f"Enrolled {user_email} into {course.name}")

    # Find all lessons with Banking or 1.5.4 in title across all chapters in data-privacy-basics
    all_lessons = frappe.get_all("Course Lesson", filters={"course": course.name}, fields=["name", "title", "chapter", "parent_lesson"])
    for l in all_lessons:
        if "banking" in l.title.lower() or "1.5.4" in l.title:
            doc = frappe.get_doc("Course Lesson", l.name)
            doc.body = interactive_body
            doc.content = None
            doc.include_in_preview = 1
            doc.save(ignore_permissions=True)
            print(f"Updated lesson {doc.name} ({doc.title}) with interactive body!")

    # Check chapters and their lessons
    for ch in frappe.get_all("Course Chapter", filters={"course": course.name}, fields=["name", "title"]):
        ch_doc = frappe.get_doc("Course Chapter", ch.name)
        print(f"Chapter: {ch_doc.name} - {ch_doc.title}")
        for idx, row in enumerate(ch_doc.lessons, 1):
            lesson_doc = frappe.get_doc("Course Lesson", row.lesson)
            print(f"  [{idx}] {lesson_doc.name}: {lesson_doc.title} (parent: {lesson_doc.parent_lesson})")
            print(f"      Learn URL: /lms/courses/{course.name}/learn/{ch_doc.name}/{lesson_doc.name}")

    frappe.db.commit()

