// discussionBlock.js
// EditorJS tool: an in-lesson discussion component.
//
// In the editor the author just names the topic. On the student page it
// mounts the standard frappe-core Discussions component (the same one the
// lesson's "Questions" tab uses) so students can start threads and reply,
// all through the existing frappe discussion APIs.
//
// Discussions.vue is intentionally lazy-loaded: it pulls in heavy
// frappe-ui/frappe dependencies, and importing this tool module (via the
// '@/utils' barrel) used to drag those dependencies into every page bundle
// and break test graphs that import '@/utils'. The component only loads when
// a discussion block actually mounts.
import { mountComponent } from '@/utils/mountComponent'

let discussionsLoader = null
function getDiscussions() {
	if (!discussionsLoader) {
		discussionsLoader = import('@/components/Discussions.vue').then(
			(mod) => mod.default
		)
	}
	return discussionsLoader
}

const toolboxIcon = `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="black" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>`

export class DiscussionBlock {
	constructor({ data, readOnly, config }) {
		this.data = data || {}
		this.readOnly = Boolean(readOnly)
		this.config = config || {}
	}

	static get toolbox() {
		return {
			title: __('Discussion'),
			icon: toolboxIcon,
		}
	}

	static get isReadOnlySupported() {
		return true
	}

	render() {
		const wrapper = document.createElement('div')
		wrapper.dataset.testid = 'discussion-block'
		if (this.readOnly) {
			const title = this.data.title || __('Discussion')
			const doctype = this.config.doctype || 'Course Lesson'
			const docname = this.config.docname
			const mount = document.createElement('div')
			wrapper.appendChild(mount)
			if (docname) {
				// Skip the mount if the block was already removed from the
				// editor before the component finished loading.
				getDiscussions().then((Discussions) => {
					if (!mount.isConnected || this.wrapper !== wrapper) return
					this.app = mountComponent(
						Discussions,
						{
							title,
							doctype,
							docname,
							emptyStateText: __(
								'Start a conversation about this topic.'
							),
						},
						mount
					)
				})
			} else {
				wrapper.innerHTML = `<div class="rounded-lg border border-dashed border-outline-gray-3 p-4 text-p-sm text-ink-gray-5">${title}</div>`
			}
		} else {
			wrapper.className =
				'discussion-block-editor rounded-lg border border-outline-gray-2 bg-surface-gray-1 p-4'
			const label = document.createElement('div')
			label.className = 'text-p-sm font-medium text-ink-gray-7 mb-1.5'
			label.textContent = __('Discussion topic')
			const input = document.createElement('input')
			input.className =
				'block w-full rounded-md border border-outline-gray-2 bg-surface-base px-3 py-2 text-p-sm text-ink-gray-8 focus:border-outline-gray-3 focus:outline-none'
			input.value = this.data.title || ''
			input.placeholder = __('e.g. Share your thoughts on this topic')
			input.addEventListener('input', (e) => {
				this.data.title = e.target.value
			})
			const hint = document.createElement('div')
			hint.className = 'mt-1.5 text-p-sm text-ink-gray-5'
			hint.textContent = __(
				'Students will see the standard discussion thread for this lesson here.'
			)
			wrapper.appendChild(label)
			wrapper.appendChild(input)
			wrapper.appendChild(hint)
		}
		this.wrapper = wrapper
		return wrapper
	}

	save() {
		return { title: this.data.title || '' }
	}
}