// problemBlock.js
// EditorJS tool: a problem component — one LMS Question (from Choice to Drag
// and Drop to Staff Graded) embedded in a lesson.
//
// In the editor the author picks an existing LMS Question. On the student
// page it mounts ProblemBlock.vue, which fetches the student-facing problem
// data (never the answer key), scores attempts through lms.lms.grading and
// shows hints / feedback.
import { call } from 'frappe-ui'
import ProblemBlock from '@/components/ProblemBlock.vue'
import { mountComponent } from '@/utils/mountComponent'

const toolboxIcon = `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="black" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`

export class ProblemTool {
	constructor({ data, readOnly, config }) {
		this.data = data || {}
		this.readOnly = Boolean(readOnly)
		this.config = config || {}
	}

	static get toolbox() {
		return {
			title: __('Problem'),
			icon: toolboxIcon,
		}
	}

	static get isReadOnlySupported() {
		return true
	}

	render() {
		const wrapper = document.createElement('div')
		wrapper.dataset.testid = 'problem-block'
		if (this.readOnly) {
			const mount = document.createElement('div')
			wrapper.appendChild(mount)
			if (this.data.question) {
				this.app = mountComponent(
					ProblemBlock,
					{
						course: this.config.course || '',
						lesson: this.config.lesson || '',
						question: this.data.question,
					},
					mount
				)
			} else {
				wrapper.innerHTML = `<div class="rounded-lg border border-dashed border-outline-gray-3 p-4 text-p-sm text-ink-gray-5">${__('Problem (no question selected)')}</div>`
			}
		} else {
			wrapper.className =
				'problem-block-editor rounded-lg border border-outline-gray-2 bg-surface-gray-1 p-4'
			const label = document.createElement('div')
			label.className = 'text-p-sm font-medium text-ink-gray-7 mb-1.5'
			label.textContent = __('Question')
			const select = document.createElement('select')
			select.className =
				'block w-full rounded-md border border-outline-gray-2 bg-surface-base px-3 py-2 text-p-sm text-ink-gray-8 focus:border-outline-gray-3 focus:outline-none'
			const placeholder = document.createElement('option')
			placeholder.value = ''
			placeholder.textContent = __('Select a question…')
			select.appendChild(placeholder)
			select.addEventListener('change', (e) => {
				this.data.question = e.target.value
			})
			const hint = document.createElement('div')
			hint.className = 'mt-1.5 text-p-sm text-ink-gray-5'
			hint.textContent = __(
				'Students answer this question inline. Go to the Question Bank to author new questions.'
			)
			wrapper.appendChild(label)
			wrapper.appendChild(select)
			wrapper.appendChild(hint)

			this.questions = call('frappe.client.get_list', {
				doctype: 'LMS Question',
				fields: ['name', 'question', 'type'],
				order_by: 'modified desc',
				limit_page_length: 300,
			}).then((rows) => {
				if (!this.wrapper) return
				for (const row of rows || []) {
					const option = document.createElement('option')
					option.value = row.name
					option.textContent = `${row.name} — ${row.type}`
					option.title = row.question
					if (row.name === this.data.question) option.selected = true
					select.appendChild(option)
				}
				return rows
			})
		}
		this.wrapper = wrapper
		return wrapper
	}

	save() {
		return { question: this.data.question || '' }
	}
}