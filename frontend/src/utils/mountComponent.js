// mountComponent.js
// Mount a Vue SFC into a plain DOM node from outside the main app render
// tree. EditorJS block tools that render live components (Discussions,
// ProblemBlock) run inside a read-only EditorJS instance where App.vue's
// provide/inject is out of reach, so each mount gets the same plugins and
// provides the main app sets up in main.js.
import { createApp } from 'vue'
import { FrappeUI, frappeRequest, setConfig } from 'frappe-ui'
import router from '@/router'
import translationPlugin from '@/translation'
import dayjs from '@/utils/dayjs'
import { initSocket } from '@/socket'
import { usersStore } from '@/stores/user'
import { createDialog } from '@/utils/dialogs'

// One extra socket shared by every block-mounted app, so a lesson with
// several discussion/problem blocks doesn't open a connection per block.
let sharedSocket = null
function getSocket() {
	if (!sharedSocket) sharedSocket = initSocket()
	return sharedSocket
}

export function mountComponent(component, props, el) {
	// Resources created inside the sub-app resolve through the same fetcher
	// the main app uses.
	setConfig('resourceFetcher', frappeRequest)
	const app = createApp(component, props)
	app.use(FrappeUI)
	app.use(router)
	app.use(translationPlugin)
	const { userResource, allUsers } = usersStore()
	app.provide('$user', userResource)
	app.provide('$allUsers', allUsers)
	app.provide('$socket', getSocket())
	app.provide('$dayjs', dayjs)
	app.config.globalProperties.$user = userResource
	app.config.globalProperties.$dialog = createDialog
	app.mount(el)
	return app
}