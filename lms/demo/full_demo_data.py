import json
import os

import frappe

from lms.lms.doctype.lms_course.lms_course import update_course_statistics
from lms.lms.utils import create_discussion_topic, create_user, get_course_progress

DEMO_PASSWORD = "demo@123"

DEMO_USERS = [
	{
		"email": "demo.instructor@example.com",
		"first_name": "Arjun",
		"last_name": "Mehta",
		"full_name": "Arjun Mehta",
		"user_image": "/assets/lms/images/instructor.png",
		"roles": ["Moderator", "Course Creator"],
	},
	{
		"email": "demo.evaluator@example.com",
		"first_name": "Sneha",
		"last_name": "Rao",
		"full_name": "Sneha Rao",
		"user_image": "/assets/lms/images/student1.jpeg",
		"roles": ["Batch Evaluator"],
	},
	{
		"email": "demo.alice@example.com",
		"first_name": "Alice",
		"last_name": "Fernandes",
		"full_name": "Alice Fernandes",
		"user_image": "/assets/lms/images/student.jpg",
		"roles": [],
	},
	{
		"email": "demo.bob@example.com",
		"first_name": "Bob",
		"last_name": "D'Souza",
		"full_name": "Bob D'Souza",
		"user_image": "/assets/lms/images/student1.jpeg",
		"roles": [],
	},
	{
		"email": "demo.carol@example.com",
		"first_name": "Carol",
		"last_name": "Thomas",
		"full_name": "Carol Thomas",
		"user_image": "/assets/lms/images/student2.jpeg",
		"roles": [],
	},
]

DEMO_COURSES = [
	{
		"title": "Complete Web Development Bootcamp",
		"category": "Web Development",
		"tags": "HTML, CSS, JavaScript, Web",
		"video_link": "SLNSSz41v_o",
		"short_introduction": "Build modern websites from scratch with HTML, CSS and JavaScript.",
		"chapters": [
			{
				"title": "HTML & CSS Fundamentals",
				"lessons": [
					{"title": "Welcome to the Bootcamp", "blocks": [{"type": "embed", "data": {"service": "youtube", "source": "https://www.youtube.com/watch?v=SLNSSz41v_o", "embed": "SLNSSz41v_o", "caption": ""}}]},
					{"title": "How the Web Works", "blocks": [{"type": "paragraph", "data": {"text": "Every website you visit is a conversation between a browser and a server. When you type a URL, the browser asks a server for files, and the server answers with HTML, CSS and JavaScript that the browser renders into a page."}}]},
					{"title": "Your First HTML Page", "blocks": [{"type": "header", "data": {"text": "The Anatomy of HTML", "level": 2}}, {"type": "list", "data": {"style": "ordered", "items": [{"content": "Open a text editor and create index.html", "items": []}, {"content": "Add the doctype, head and body structure", "items": []}, {"content": "Save and open the file in your browser", "items": []}]}}]},
				],
			},
			{
				"title": "JavaScript Essentials",
				"lessons": [
					{"title": "Variables and Data Types", "blocks": [{"type": "paragraph", "data": {"text": "JavaScript stores values in variables. Strings hold text, numbers hold quantities, booleans hold true or false, and arrays hold lists of values."}}]},
					{"title": "Functions and Events", "blocks": [{"type": "paragraph", "data": {"text": "Functions bundle reusable logic. Events let your page react — a click, a keypress, a form submit — by running a function in response."}}]},
				],
			},
			{
				"title": "Assessments",
				"lessons": [
					{"title": "Web Development Quiz", "blocks": [{"type": "quiz", "data": {"quiz": "Web Development Basics Quiz"}}]},
					{"title": "Build a Personal Portfolio Page", "blocks": [{"type": "assignment", "data": {"assignment": "Build a Personal Portfolio Page"}}]},
				],
			},
		],
	},
	{
		"title": "Python for Data Science",
		"category": "Data Science",
		"tags": "Python, Pandas, Data",
		"video_link": "gFXVCWmVQvQ",
		"short_introduction": "Analyse data with Python, Pandas and Jupyter notebooks.",
		"chapters": [
			{
				"title": "Python Basics",
				"lessons": [
					{"title": "Setting Up Python", "blocks": [{"type": "paragraph", "data": {"text": "Install Python and Jupyter, then run your first notebook. Cells evaluate top to bottom and remember their state, so exploration is fast and iterative."}}]},
					{"title": "Lists, Tuples and Dictionaries", "blocks": [{"type": "paragraph", "data": {"text": "Python offers three core collections: lists for ordered values, tuples for fixed records, and dictionaries for key-value lookups."}}]},
				],
			},
			{
				"title": "Data Analysis with Pandas",
				"lessons": [
					{"title": "Loading Data with Pandas", "blocks": [{"type": "header", "data": {"text": "read_csv and friends", "level": 2}}, {"type": "list", "data": {"style": "unordered", "items": [{"content": "read_csv loads tabular data into a DataFrame", "items": []}, {"content": "df.head() previews the first rows", "items": []}, {"content": "df.describe() summarises numeric columns", "items": []}]}}]},
					{"title": "Filtering and Grouping", "blocks": [{"type": "paragraph", "data": {"text": "Boolean masks filter rows, and groupby aggregates them. Together they answer most business questions: averages per region, totals per month, outliers per product."}}]},
				],
			},
			{
				"title": "Assessments",
				"lessons": [
					{"title": "Python Data Science Quiz", "blocks": [{"type": "quiz", "data": {"quiz": "Python Data Science Quiz"}}]},
					{"title": "Python Data Analysis Task", "blocks": [{"type": "assignment", "data": {"assignment": "Python Data Analysis Task"}}]},
				],
			},
		],
	},
	{
		"title": "UI/UX Design Fundamentals",
		"category": "Design",
		"tags": "Design, UX, Figma",
		"video_link": "VIt_bsbBjLI",
		"short_introduction": "Learn the principles behind great user interfaces and experiences.",
		"chapters": [
			{
				"title": "Design Principles",
				"lessons": [
					{"title": "Hierarchy, Contrast and Spacing", "blocks": [{"type": "paragraph", "data": {"text": "Hierarchy tells users what matters first. Contrast makes it legible, and consistent spacing creates rhythm. Master these three and every screen you design improves."}}]},
					{"title": "Colour and Typography", "blocks": [{"type": "paragraph", "data": {"text": "Pick a small palette, not a rainbow. Pair a display typeface with a reading typeface, and keep line lengths between 45 and 75 characters."}}]},
				],
			},
			{
				"title": "Assessments",
				"lessons": [
					{"title": "Design Principles Quiz", "blocks": [{"type": "quiz", "data": {"quiz": "Design Principles Quiz"}}]},
					{"title": "Design a Mobile App Screen", "blocks": [{"type": "assignment", "data": {"assignment": "Design a Mobile App Screen"}}]},
				],
			},
		],
	},
]

DEMO_QUIZZES = [
	{
		"title": "Web Development Basics Quiz",
		"passing_percentage": 60,
		"questions": [
			{"question": "Which language structures the content of a web page?", "type": "Choices", "option_1": "HTML", "is_correct_1": 1, "option_2": "CSS", "is_correct_2": 0, "option_3": "JavaScript", "is_correct_3": 0, "marks": 5},
			{"question": "What does CSS control?", "type": "Choices", "option_1": "Data storage", "is_correct_1": 0, "option_2": "Appearance and layout", "is_correct_2": 1, "option_3": "Server logic", "is_correct_3": 0, "marks": 5},
			{"question": "Which of these is a JavaScript data type?", "type": "Choices", "option_1": "String", "is_correct_1": 1, "option_2": "Paragraph", "is_correct_2": 0, "option_3": "Header", "is_correct_3": 0, "marks": 5},
			{"question": "A function in JavaScript runs automatically every time a page loads.", "type": "Choices", "option_1": "True", "is_correct_1": 0, "option_2": "False", "is_correct_2": 1, "marks": 5},
			{"question": "Name one way to react to a user clicking a button.", "type": "User Input", "possibility_1": "event listener", "marks": 5},
		],
	},
	{
		"title": "Python Data Science Quiz",
		"passing_percentage": 60,
		"questions": [
			{"question": "Which Pandas object stores tabular data?", "type": "Choices", "option_1": "DataFrame", "is_correct_1": 1, "option_2": "DataList", "is_correct_2": 0, "option_3": "DataTuple", "is_correct_3": 0, "marks": 5},
			{"question": "How do you preview the first rows of a DataFrame?", "type": "Choices", "option_1": "df.head()", "is_correct_1": 1, "option_2": "df.first()", "is_correct_2": 0, "option_3": "df.top()", "is_correct_3": 0, "marks": 5},
			{"question": "Which collection type is best for key-value lookups?", "type": "Choices", "option_1": "Dictionary", "is_correct_1": 1, "option_2": "Tuple", "is_correct_2": 0, "option_3": "Set", "is_correct_3": 0, "marks": 5},
			{"question": "What does groupby do?", "type": "Choices", "option_1": "Aggregates rows by a key", "is_correct_1": 1, "option_2": "Deletes duplicate rows", "is_correct_2": 0, "option_3": "Sorts the columns", "is_correct_3": 0, "marks": 5},
			{"question": "Mention one function used to load a CSV file.", "type": "User Input", "possibility_1": "read_csv", "marks": 5},
		],
	},
	{
		"title": "Design Principles Quiz",
		"passing_percentage": 70,
		"questions": [
			{"question": "What does visual hierarchy do?", "type": "Choices", "option_1": "Orders content by importance", "is_correct_1": 1, "option_2": "Adds more colours", "is_correct_2": 0, "option_3": "Compresses images", "is_correct_3": 0, "marks": 5},
			{"question": "What is a good reading line length?", "type": "Choices", "option_1": "45-75 characters", "is_correct_1": 1, "option_2": "Over 120 characters", "is_correct_2": 0, "option_3": "Under 20 characters", "is_correct_3": 0, "marks": 5},
			{"question": "Consistent spacing creates a sense of rhythm in a layout.", "type": "Choices", "option_1": "True", "is_correct_1": 1, "option_2": "False", "is_correct_2": 0, "marks": 5},
			{"question": "How many hues should a small interface palette typically contain?", "type": "Choices", "option_1": "A few, used consistently", "is_correct_1": 1, "option_2": "As many as possible", "is_correct_2": 0, "option_3": "Exactly twenty", "is_correct_3": 0, "marks": 5},
		],
	},
]

DEMO_ASSIGNMENTS = [
	{
		"title": "Build a Personal Portfolio Page",
		"question": "Create a one-page portfolio with HTML and CSS: a header with your name, an about section, and a grid of three project cards. Style it with a consistent colour palette and clean spacing.",
		"type": "Text",
		"course_title": "Complete Web Development Bootcamp",
		"show_answer": 0,
		"answer": "",
	},
	{
		"title": "Python Data Analysis Task",
		"question": "Load a CSV of sales records with Pandas, then report: total revenue, revenue per region, and the top 3 products by units sold. Paste your code and the outputs.",
		"type": "Text",
		"course_title": "Python for Data Science",
		"show_answer": 0,
		"answer": "",
	},
	{
		"title": "Design a Mobile App Screen",
		"question": "Design a single mobile screen for a fitness tracker app (dashboard with today's stats and a weekly chart). Submit a link to your Figma file or a hosted preview.",
		"type": "URL",
		"course_title": "UI/UX Design Fundamentals",
		"show_answer": 0,
		"answer": "",
	},
]

DEMO_PROGRAMS = [
	{
		"title": "Full-Stack Web Development Path",
		"published": 1,
		"enforce_course_order": 1,
		"courses": ["Complete Web Development Bootcamp", "UI/UX Design Fundamentals"],
		"members": ["demo.alice@example.com", "demo.bob@example.com"],
	},
	{
		"title": "Data Science Career Track",
		"published": 1,
		"enforce_course_order": 0,
		"courses": ["Python for Data Science"],
		"members": ["demo.carol@example.com"],
	},
]

DEMO_BATCHES = [
	{
		"title": "Web Dev Bootcamp — July Cohort",
		"description": "Live weekday sessions for the Complete Web Development Bootcamp.",
		"batch_details": "Classes run Monday to Friday. Recordings stay available for a week after each session.",
		"category": "Web Development",
		"published": 1,
		"seat_count": 30,
		"medium": "Online",
		"allow_self_enrollment": 1,
		"timezone": "Asia/Kolkata",
		"start_day_offset": 7,
		"end_day_offset": 45,
		"start_time": "10:00:00",
		"end_time": "12:00:00",
		"courses": [{"course_title": "Complete Web Development Bootcamp", "evaluator": "demo.evaluator@example.com"}],
		"students": ["demo.alice@example.com", "demo.bob@example.com"],
	},
	{
		"title": "Data Science — Weekend Batch",
		"description": "Weekend classes for Python for Data Science.",
		"batch_details": "Saturdays and Sundays from 3 PM to 5 PM.",
		"category": "Data Science",
		"published": 1,
		"seat_count": 20,
		"medium": "Online",
		"allow_self_enrollment": 1,
		"timezone": "Asia/Kolkata",
		"start_day_offset": 10,
		"end_day_offset": 60,
		"start_time": "15:00:00",
		"end_time": "17:00:00",
		"courses": [{"course_title": "Python for Data Science", "evaluator": "demo.evaluator@example.com"}],
		"students": ["demo.carol@example.com"],
	},
]

DEMO_JOBS = [
	{
		"job_title": "Frontend Developer",
		"company_name": "Acme Corp",
		"location": "Mumbai",
		"country": "India",
		"type": "Full Time",
		"status": "Open",
		"description": "We are looking for a frontend developer who loves clean HTML, CSS and JavaScript. You will build interfaces for our learning platform.",
		"company_website": "https://www.acme.example.com",
		"company_email_address": "hr@acme.example.com",
		"company_logo": "/assets/lms/images/course_card.jpeg",
	},
	{
		"job_title": "Data Analyst",
		"company_name": "TechNova",
		"location": "Bengaluru",
		"country": "India",
		"type": "Full Time",
		"status": "Open",
		"description": "Join our analytics team to turn raw data into dashboards and decisions using Python and SQL.",
		"company_website": "https://www.technova.example.com",
		"company_email_address": "careers@technova.example.com",
		"company_logo": "/assets/lms/images/course_card.jpeg",
	},
	{
		"job_title": "UI/UX Designer",
		"company_name": "PixelWorks",
		"location": "Hyderabad",
		"country": "India",
		"type": "Part Time",
		"status": "Closed",
		"description": "Part-time designer for mobile app prototypes. Figma expertise required.",
		"company_website": "https://www.pixelworks.example.com",
		"company_email_address": "hello@pixelworks.example.com",
		"company_logo": "/assets/lms/images/course_card.jpeg",
	},
]

DEMO_APPLICATIONS = [
	{"user": "demo.alice@example.com", "job_title": "Frontend Developer"},
	{"user": "demo.bob@example.com", "job_title": "Data Analyst"},
]

DEMO_REVIEWS = [
	{"user": "demo.alice@example.com", "course_title": "Complete Web Development Bootcamp", "rating": 0.9, "review": "Excellent bootcamp! The lessons are bite-sized and the quiz really helped me check my understanding."},
	{"user": "demo.bob@example.com", "course_title": "Complete Web Development Bootcamp", "rating": 0.75, "review": "Very practical content. I built my portfolio while following along."},
	{"user": "demo.carol@example.com", "course_title": "Python for Data Science", "rating": 0.85, "review": "Great introduction to Pandas. The data analysis task was challenging but rewarding."},
	{"user": "demo.carol@example.com", "course_title": "Complete Web Development Bootcamp", "rating": 0.8, "review": "Clean structure and helpful examples."},
]

DEMO_PROGRESS = [
	{"user": "demo.alice@example.com", "course_title": "Complete Web Development Bootcamp", "limit": None},
	{"user": "demo.bob@example.com", "course_title": "Complete Web Development Bootcamp", "limit": 3},
	{"user": "demo.bob@example.com", "course_title": "Python for Data Science", "limit": 2},
	{"user": "demo.carol@example.com", "course_title": "Python for Data Science", "limit": None},
	{"user": "demo.carol@example.com", "course_title": "Complete Web Development Bootcamp", "limit": 1},
]

DEMO_ENROLLMENTS = [
	{"user": "demo.carol@example.com", "course_title": "Complete Web Development Bootcamp"},
	{"user": "demo.bob@example.com", "course_title": "Python for Data Science"},
]


def create_demo_data():
	frappe.set_user("Administrator")
	users = {u["email"]: _create_user(u) for u in DEMO_USERS}
	for email in users:
		_set_password(email)
	categories = {name: _ensure_category(name) for name in ["Web Development", "Data Science", "Design"]}

	courses = {}
	quizzes = {q["title"]: _create_quiz(q) for q in DEMO_QUIZZES}
	assignments = {a["title"]: _create_assignment(a) for a in DEMO_ASSIGNMENTS}

	for spec in DEMO_COURSES:
		courses[spec["title"]] = _create_course(spec, quizzes, assignments)

	for spec in DEMO_ASSIGNMENTS:
		_link_assignment_course(spec, courses)

	for prog in DEMO_PROGRAMS:
		_create_program(prog, courses)

	batches = {}
	for spec in DEMO_BATCHES:
		batches[spec["title"]] = _create_batch(spec, courses)

	for spec in DEMO_BATCHES:
		for student in spec["students"]:
			_enroll_in_batch(users[student], batches[spec["title"]])

	for spec in DEMO_ENROLLMENTS:
		_enroll(users[spec["user"]], courses[spec["course_title"]])

	for spec in DEMO_PROGRESS:
		_create_progress(courses[spec["course_title"]], users[spec["user"]], spec["limit"])

	for spec in DEMO_REVIEWS:
		_create_review(courses[spec["course_title"]], users[spec["user"]], spec["rating"], spec["review"])

	for spec in DEMO_JOBS:
		_create_job(spec)

	jobs_by_title = {j["job_title"]: _job_by_title(j["job_title"]) for j in DEMO_JOBS}
	for spec in DEMO_APPLICATIONS:
		_create_application(users[spec["user"]], jobs_by_title[spec["job_title"]])

	first_lesson = frappe.get_all(
		"Course Lesson",
		filters={"course": courses["Complete Web Development Bootcamp"].name},
		limit=1,
		order_by="creation asc",
	)
	if first_lesson:
		_create_discussion(users["demo.alice@example.com"], first_lesson[0].name)

	update_course_statistics()
	frappe.db.set_single_value("LMS Settings", "demo_data_present", 1)
	frappe.db.commit()

	print(
		f"""
Demo data created successfully:
  Users: {len(users)} (instructor, evaluator, 3 students)
  Courses: {len(courses)}
  Chapters/Lessons: {frappe.db.count("Course Chapter", {"course": ["in", [c.name for c in courses.values()]]})} / {frappe.db.count("Course Lesson", {"course": ["in", [c.name for c in courses.values()]]})}
  Quizzes: {len(quizzes)} (questions: {frappe.db.count("LMS Question")})
  Assignments: {len(assignments)}
  Programs: {len(DEMO_PROGRAMS)}
  Batches: {len(batches)}
  Job opportunities: {len(DEMO_JOBS)}
  Job applications: {len(DEMO_APPLICATIONS)}
  Enrollments: {frappe.db.count("LMS Enrollment", {"member": ["in", [u["email"] for u in DEMO_USERS[2:]]]})}
  Reviews: {len(DEMO_REVIEWS)}

Login with password '{DEMO_PASSWORD}' for all demo users.
"""
	)


def delete_demo_data():
	frappe.set_user("Administrator")
	deleted = []

	def delete(doctype, name):
		try:
			frappe.delete_doc(doctype, name, force=1, ignore_missing=True)
			deleted.append((doctype, name))
		except Exception:
			frappe.log_error(frappe.get_traceback(), "demo data cleanup")

	for user in DEMO_USERS:
		email = user["email"]
		if frappe.db.exists("User", email):
			for doctype in [
				"LMS Assignment Submission",
				"LMS Course Progress",
				"LMS Course Review",
				"LMS Enrollment",
				"LMS Batch Enrollment",
				"LMS Program Member",
			]:
				for name in frappe.get_all(doctype, {"member": email}, pluck="name"):
					delete(doctype, name)

	for spec in DEMO_APPLICATIONS:
		job = _job_by_title(spec["job_title"])
		if job:
			for name in frappe.get_all("LMS Job Application", {"job": job.name}, pluck="name"):
				delete("LMS Job Application", name)

	for spec in DEMO_JOBS:
		if frappe.db.exists("Job Opportunity", {"job_title": spec["job_title"]}):
			delete("Job Opportunity", _job_by_title(spec["job_title"]).name)

	for spec in DEMO_BATCHES:
		if frappe.db.exists("LMS Batch", {"title": spec["title"]}):
			delete("LMS Batch", frappe.db.get_value("LMS Batch", {"title": spec["title"]}))

	if frappe.db.exists("Course Evaluator", "demo.evaluator@example.com"):
		delete("Course Evaluator", "demo.evaluator@example.com")

	for spec in DEMO_PROGRAMS:
		if frappe.db.exists("LMS Program", {"title": spec["title"]}):
			delete("LMS Program", frappe.db.get_value("LMS Program", {"title": spec["title"]}))

	for spec in DEMO_ASSIGNMENTS:
		if frappe.db.exists("LMS Assignment", {"title": spec["title"]}):
			delete("LMS Assignment", frappe.db.get_value("LMS Assignment", {"title": spec["title"]}))

	for spec in DEMO_QUIZZES:
		quiz = frappe.db.get_value("LMS Quiz", {"title": spec["title"]})
		if quiz:
			for question in frappe.get_all("LMS Quiz Question", {"parent": quiz}, pluck="question"):
				delete("LMS Question", question)
			delete("LMS Quiz", quiz)

	for spec in DEMO_COURSES:
		course = frappe.db.get_value("LMS Course", {"title": spec["title"]})
		if not course:
			continue
		for chapter in frappe.get_all("Course Chapter", {"course": course}, pluck="name"):
			for lesson in frappe.get_all("Course Lesson", {"chapter": chapter}, pluck="name"):
				for topic in frappe.get_all(
					"Discussion Topic", {"reference_doctype": "Course Lesson", "reference_docname": lesson},
					pluck="name",
				):
					delete("Discussion Topic", topic)
				delete("Course Lesson", lesson)
			delete("Course Chapter", chapter)
		delete("LMS Course", course)

	for user in DEMO_USERS:
		if frappe.db.exists("User", user["email"]):
			delete("User", user["email"])

	frappe.db.set_single_value("LMS Settings", "demo_data_present", 0)
	frappe.db.commit()
	print(f"Deleted {len(deleted)} demo documents.")


def _create_user(spec):
	email = spec["email"]
	if frappe.db.exists("User", email):
		return frappe.get_doc("User", email)
	return create_user(
		email=email,
		first_name=spec["first_name"],
		last_name=spec["last_name"],
		full_name=spec["full_name"],
		user_image=spec["user_image"],
		roles=spec["roles"],
	)


def _set_password(email):
	from frappe.utils.password import update_password

	if not frappe.db.get_value("User", email, "enabled"):
		return
	update_password(email, DEMO_PASSWORD)
	print(f"Password set for {email} -> {DEMO_PASSWORD}")


def _ensure_category(name):
	if frappe.db.exists("LMS Category", name):
		return frappe.get_doc("LMS Category", name)
	doc = frappe.new_doc("LMS Category")
	doc.category = name
	doc.save()
	return doc


def _create_course(spec, quizzes, assignments):
	title = spec["title"]
	if frappe.db.exists("LMS Course", {"title": title}):
		return frappe.get_doc("LMS Course", {"title": title})

	course = frappe.new_doc("LMS Course")
	course.update(
		{
			"title": title,
			"category": spec["category"],
			"tags": spec["tags"],
			"published": 1,
			"video_link": spec["video_link"],
			"short_introduction": spec["short_introduction"],
			"image": "/assets/lms/images/course_card.jpeg",
			"instructors": [{"instructor": "demo.instructor@example.com"}],
			"description": f"<p>{spec['short_introduction']}</p>",
		}
	)
	course.save()

	for chapter_spec in spec["chapters"]:
		chapter = _create_chapter(course, chapter_spec["title"])
		for lesson_spec in chapter_spec["lessons"]:
			_create_lesson(course, chapter, lesson_spec["title"], lesson_spec["blocks"], quizzes, assignments)

	return course


def _create_chapter(course, title):
	exists = frappe.db.exists("Course Chapter", {"course": course.name, "title": title})
	if exists:
		return frappe.get_doc("Course Chapter", exists)
	chapter = frappe.new_doc("Course Chapter")
	chapter.course = course.name
	chapter.title = title
	chapter.save()
	course.reload()
	course.append("chapters", {"chapter": chapter.name})
	course.save()
	return chapter


def _create_lesson(course, chapter, title, blocks, quizzes, assignments):
	exists = frappe.db.exists(
		"Course Lesson", {"course": course.name, "chapter": chapter.name, "title": title}
	)
	if exists:
		return frappe.get_doc("Course Lesson", exists)

	resolved_blocks = []
	for block in blocks:
		if block["type"] == "quiz":
			block = {"type": "quiz", "data": {"quiz": quizzes[block["data"]["quiz"]].name}}
		elif block["type"] == "assignment":
			block = {
				"type": "assignment",
				"data": {"assignment": assignments[block["data"]["assignment"]].name},
			}
		resolved_blocks.append(block)

	lesson = frappe.new_doc("Course Lesson")
	lesson.course = course.name
	lesson.chapter = chapter.name
	lesson.title = title
	lesson.content = json.dumps({"time": 1772449622100, "blocks": resolved_blocks, "version": "2.29.0"})
	lesson.save()

	chapter.reload()
	chapter.append("lessons", {"lesson": lesson.name})
	chapter.save()
	return lesson


def _create_question(spec):
	doc = frappe.new_doc("LMS Question")
	doc.update(
		{
			"question": spec["question"],
			"type": spec["type"],
			"option_1": spec.get("option_1"),
			"is_correct_1": spec.get("is_correct_1", 0),
			"option_2": spec.get("option_2"),
			"is_correct_2": spec.get("is_correct_2", 0),
			"option_3": spec.get("option_3"),
			"is_correct_3": spec.get("is_correct_3", 0),
			"possibility_1": spec.get("possibility_1"),
		}
	)
	doc.save()
	return doc


def _create_quiz(spec):
	title = spec["title"]
	if frappe.db.exists("LMS Quiz", {"title": title}):
		return frappe.get_doc("LMS Quiz", {"title": title})

	quiz = frappe.new_doc("LMS Quiz")
	quiz.update({"title": title, "passing_percentage": spec["passing_percentage"], "total_marks": 0})
	for question_spec in spec["questions"]:
		question = _create_question(question_spec)
		quiz.append("questions", {"question": question.name, "marks": question_spec.get("marks", 5)})
	quiz.save()
	return quiz


def _create_assignment(spec):
	title = spec["title"]
	if frappe.db.exists("LMS Assignment", {"title": title}):
		return frappe.get_doc("LMS Assignment", {"title": title})

	doc = frappe.new_doc("LMS Assignment")
	doc.update(
		{
			"title": title,
			"question": spec["question"],
			"type": spec["type"],
			"show_answer": spec["show_answer"],
			"answer": spec["answer"],
			"grade_assignment": 1,
		}
	)
	course = frappe.db.get_value("LMS Course", {"title": spec["course_title"]})
	if course:
		doc.course = course
	doc.save()
	return doc


def _link_assignment_course(spec, courses):
	doc = frappe.get_doc("LMS Assignment", {"title": spec["title"]})
	course = courses[spec["course_title"]].name
	if doc.course != course:
		doc.course = course
		doc.save()


def _create_program(spec, courses):
	title = spec["title"]
	if frappe.db.exists("LMS Program", {"title": title}):
		return frappe.get_doc("LMS Program", {"title": title})

	doc = frappe.new_doc("LMS Program")
	doc.update({"title": title, "published": spec["published"], "enforce_course_order": spec["enforce_course_order"]})
	for course_title in spec["courses"]:
		doc.append("program_courses", {"course": courses[course_title].name})
	for member in spec["members"]:
		doc.append("program_members", {"member": member})
	doc.save()
	return doc


def _create_batch(spec, courses):
	title = spec["title"]
	if frappe.db.exists("LMS Batch", {"title": title}):
		return frappe.get_doc("LMS Batch", {"title": title})

	doc = frappe.new_doc("LMS Batch")
	doc.update(
		{
			"title": title,
			"description": spec["description"],
			"batch_details": spec["batch_details"],
			"category": spec["category"],
			"published": spec["published"],
			"seat_count": spec["seat_count"],
			"medium": spec["medium"],
			"allow_self_enrollment": spec["allow_self_enrollment"],
			"timezone": spec["timezone"],
			"start_date": frappe.utils.add_days(frappe.utils.today(), spec["start_day_offset"]),
			"end_date": frappe.utils.add_days(frappe.utils.today(), spec["end_day_offset"]),
			"start_time": spec["start_time"],
			"end_time": spec["end_time"],
			"instructors": [{"instructor": "demo.instructor@example.com"}],
		}
	)
	for course_spec in spec["courses"]:
		doc.append(
			"courses",
			{
				"course": courses[course_spec["course_title"]].name,
				"evaluator": _ensure_course_evaluator(course_spec["evaluator"]),
			},
		)
	doc.save()
	return doc


def _ensure_course_evaluator(email):
	if frappe.db.exists("Course Evaluator", email):
		return email
	doc = frappe.new_doc("Course Evaluator")
	doc.evaluator = email
	doc.save()
	return doc.name


def _enroll_in_batch(student, batch):
	if frappe.db.exists("LMS Batch Enrollment", {"member": student.name, "batch": batch.name}):
		return
	doc = frappe.new_doc("LMS Batch Enrollment")
	doc.member = student.name
	doc.batch = batch.name
	doc.save()


def _enroll(student, course):
	if frappe.db.exists("LMS Enrollment", {"member": student.name, "course": course.name}):
		return
	doc = frappe.new_doc("LMS Enrollment")
	doc.member = student.name
	doc.course = course.name
	doc.save()


def _create_progress(course, student, limit=None):
	lessons = frappe.get_all(
		"Course Lesson",
		{"course": course.name},
		pluck="name",
		limit=limit,
		order_by="creation asc",
	)
	for lesson in lessons:
		exists = frappe.db.exists(
			"LMS Course Progress", {"member": student.name, "lesson": lesson, "course": course.name}
		)
		if exists:
			continue
		doc = frappe.new_doc("LMS Course Progress")
		doc.member = student.name
		doc.lesson = lesson
		doc.course = course.name
		doc.status = "Complete"
		doc.save()

	progress = get_course_progress(course.name, student.name)
	frappe.db.set_value(
		"LMS Enrollment", {"member": student.name, "course": course.name}, "progress", progress
	)


def _create_review(course, student, rating, text):
	exists = frappe.db.exists("LMS Course Review", {"owner": student.name, "course": course.name})
	if exists:
		return
	frappe.session.user = student.name
	review = frappe.new_doc("LMS Course Review")
	review.course = course.name
	review.rating = rating
	review.review = text
	review.save()
	frappe.set_user("Administrator")


def _create_job(spec):
	if frappe.db.exists("Job Opportunity", {"job_title": spec["job_title"]}):
		return _job_by_title(spec["job_title"])
	doc = frappe.new_doc("Job Opportunity")
	doc.update(
		{
			"job_title": spec["job_title"],
			"company_name": spec["company_name"],
			"location": spec["location"],
			"country": spec["country"],
			"type": spec["type"],
			"status": spec["status"],
			"description": spec["description"],
			"company_website": spec["company_website"],
			"company_email_address": spec["company_email_address"],
			"company_logo": spec["company_logo"],
		}
	)
	doc.save()
	return doc


def _job_by_title(title):
	return frappe.get_doc("Job Opportunity", {"job_title": title})


def _create_application(user, job):
	if frappe.db.exists("LMS Job Application", {"user": user.name, "job": job.name}):
		return
	resume_path = frappe.utils.get_site_path("public", "files", "demo_resume.pdf")
	if not os.path.exists(resume_path):
		with open(resume_path, "wb") as f:
			f.write(b"%PDF-1.4\nDemo resume for LMS testing.\n")
	doc = frappe.new_doc("LMS Job Application")
	doc.user = user.name
	doc.job = job.name
	doc.resume = "/files/demo_resume.pdf"
	doc.save()


def _create_discussion(student, lesson):
	frappe.session.user = student.name
	topic = create_discussion_topic("Course Lesson", lesson)
	reply = frappe.new_doc("Discussion Reply")
	reply.topic = topic.name
	reply.reply = "Great lesson! When is the next one coming?"
	reply.save()
	frappe.set_user("Administrator")
