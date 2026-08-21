export const MAX_IMPORT_OPTIONS = 10

const OPTION_LINE_RE = /^\s*(?:[a-zA-Z][):.]|[-*•])\s*(.*)$/

export function parseQuestionsTxt(text) {
	if (typeof text !== 'string') {
		return { questions: [], errors: [{ index: 1, message: 'Empty file.' }] }
	}

	let normalized = text.replace(/\r\n?/g, '\n')
	let blocks = normalized.split(/\n[ \t]*\n+/)
	blocks = blocks.map((block) => block.trim()).filter(Boolean)

	const questions = []
	const errors = []

	blocks.forEach((block, i) => {
		try {
			questions.push(parseBlock(block))
		} catch (err) {
			errors.push({ index: i + 1, message: err.message })
		}
	})

	return { questions, errors }
}

function parseBlock(block) {
	const lines = block.split('\n').map((line) => line.trimEnd())
	const questionLines = []
	const optionLines = []

	lines.forEach((line) => {
		const match = OPTION_LINE_RE.exec(line)
		if (match) {
			optionLines.push(match[1])
		} else if (line.trim()) {
			questionLines.push(line.trim())
		}
	})

	const questionText = questionLines.join(' ')
	if (!questionText) {
		throw new Error('Question text is missing.')
	}
	if (!optionLines.length) {
		throw new Error('No options found. Put each option on its own line starting with a letter (a) b) c) etc.).')
	}
	if (optionLines.length > MAX_IMPORT_OPTIONS) {
		throw new Error(`Too many options (${optionLines.length}). A question supports up to ${MAX_IMPORT_OPTIONS} options.`)
	}

	const options = optionLines.map((raw) => {
		let text = raw.trim()
		let correct = false
		if (text.startsWith('*')) {
			correct = true
			text = text.slice(1).trim()
		} else if (text.endsWith('*')) {
			correct = true
			text = text.slice(0, -1).trim()
		}
		return { text, correct }
	})

	if (options.length < 2) {
		throw new Error('At least two options are required.')
	}
	if (!options.some((option) => option.correct)) {
		throw new Error('Mark the correct answer with an asterisk. Example: b) Mars*')
	}
	if (options.some((option) => !option.text)) {
		throw new Error('An option is empty.')
	}

	const question = { question: questionText, type: 'Choices', marks: 1 }
	options.forEach((option, index) => {
		question[`option_${index + 1}`] = option.text
		question[`is_correct_${index + 1}`] = option.correct
	})

	return question
}

export const SAMPLE_QUESTIONS_TXT = [
	'What is the capital of France?',
	'a) Paris*',
	'b) London',
	'c) Berlin',
	'd) Madrid',
	'',
	'Which planet is called the Red Planet?',
	'a) Venus',
	'b) Mars*',
	'c) Jupiter',
	'd) Saturn',
	'',
	'Which of these is a renewable energy source?',
	'a) Coal',
	'b) Petroleum',
	'c) Solar*',
	'd) Natural gas',
].join('\n')