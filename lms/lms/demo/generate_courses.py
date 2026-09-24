import frappe

def generate():
    """Generates 12 different courses (4 Free, 4 Paid, 4 Featured) with some content."""
    
    course_configs = [
        {"title": "Free Course 1: Basics of HTML", "type": "Free"},
        {"title": "Free Course 2: CSS Fundamentals", "type": "Free"},
        {"title": "Free Course 3: Javascript 101", "type": "Free"},
        {"title": "Free Course 4: Vue.js Introduction", "type": "Free"},
        
        {"title": "Paid Course 1: Advanced Vue.js Patterns", "type": "Paid"},
        {"title": "Paid Course 2: Fullstack Frappe Development", "type": "Paid"},
        {"title": "Paid Course 3: Mastering Backend Architecture", "type": "Paid"},
        {"title": "Paid Course 4: DevOps for Beginners", "type": "Paid"},
        
        {"title": "Featured Course 1: The Complete Web Dev Bootcamp", "type": "Featured"},
        {"title": "Featured Course 2: Python for Data Science", "type": "Featured"},
        {"title": "Featured Course 3: Machine Learning Masterclass", "type": "Featured"},
        {"title": "Featured Course 4: System Design Interviews", "type": "Featured"},
    ]
    
    # Get an instructor
    instructor = frappe.db.get_value("User", {"name": ["not in", ("Administrator", "Guest")]}, "name")
    if not instructor:
        instructor = "Administrator"
        
    for config in course_configs:
        title = config["title"]
        course_type = config["type"]
        
        if frappe.db.exists("LMS Course", {"title": title}):
            # We skip if it already exists, or we could delete it, but skipping is fine
            continue
            
        course = frappe.new_doc("LMS Course")
        course.update({
            "title": title,
            "short_introduction": f"This is a {course_type} course about {title.split(': ')[-1]}.",
            "description": f"Detailed description for {title}.",
            "published": 1,
            "instructors": [{"instructor": instructor}],
            "course_type": course_type,
            "card_gradient": "Blue"
        })
        
        if course_type in ["Paid", "Featured"]:
            course.paid_course = 1
            course.course_price = 499
            course.currency = "INR"
            
        course.save(ignore_permissions=True)
        
        # Add Chapter
        chapter = frappe.new_doc("Course Chapter")
        chapter.course = course.name
        chapter.title = "Introduction"
        chapter.save(ignore_permissions=True)
        
        # Reload course to avoid TimestampMismatchError
        course = frappe.get_doc("LMS Course", course.name)
        course.append("chapters", {"chapter": chapter.name})
        course.save(ignore_permissions=True)
        
        # Add Lesson
        lesson = frappe.new_doc("Course Lesson")
        lesson.course = course.name
        lesson.chapter = chapter.name
        lesson.title = "Welcome to the Course"
        lesson.content = f'{{"time":1772450228627,"blocks":[{{"id":"bj6mK0D36z","type":"paragraph","data":{{"text":"Welcome!"}}}}]}}'
        lesson.save(ignore_permissions=True)
        
        # Reload chapter
        chapter = frappe.get_doc("Course Chapter", chapter.name)
        chapter.append("lessons", {"lesson": lesson.name})
        chapter.save(ignore_permissions=True)
        
        print(f"Created {course_type} course: {title}")
        
    frappe.db.commit()
    print("Generation complete.")
