<script setup lang="ts">
import { onMounted, ref, shallowRef, watch } from 'vue'
import { useRouter } from 'vue-router'
import jsQR from 'jsqr'
import ResponsiveDialog from '@/components/ResponsiveDialog.vue'
import { useCameraStream } from '@/composables/useCameraStream'
import { useToast } from '@/composables/useToast'

/** Scans repair labels and opens the repair. Camera runs only while open. */
const open = defineModel<boolean>({ required: true })

const router = useRouter()
const toast = useToast()

// Labels encode <PUBLIC_URL>/edit/<qr_token> (see label_service.py)
const REPAIR_URL_PATTERN = /\/edit\/([a-f0-9]{32})\b/

const videoElement = ref<HTMLVideoElement | null>(null)
const canvasElement = ref<HTMLCanvasElement | null>(null)
const scanning = shallowRef(false)
const camera = useCameraStream(videoElement)
let animationFrameId: number | null = null

watch(open, (isOpen) => {
  if (isOpen) {
    void start()
  } else {
    stop()
  }
})

// App.vue mounts the dialog lazily, already open on first use: the watcher above
// does not fire for that, so start once the dialog is rendered
onMounted(() => {
  if (open.value) void start()
})

async function start() {
  const started = await camera.start()
  if (started && open.value) {
    scanning.value = true
    scanFrame()
  } else if (camera.permissionDenied.value) {
    toast.error('Kein Zugriff auf die Kamera. Bitte Berechtigung im Browser erlauben.')
  }
}

function stop() {
  scanning.value = false
  if (animationFrameId !== null) {
    cancelAnimationFrame(animationFrameId)
    animationFrameId = null
  }
  camera.stop()
}

function close() {
  open.value = false
}

function scanFrame() {
  const video = videoElement.value
  const canvas = canvasElement.value
  if (!video || !canvas || !scanning.value) return

  const ctx = canvas.getContext('2d')
  if (!ctx) return

  canvas.width = video.videoWidth
  canvas.height = video.videoHeight

  if (canvas.width > 0 && canvas.height > 0) {
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height)
    const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height)
    const code = jsQR(imageData.data, imageData.width, imageData.height, {
      inversionAttempts: 'dontInvert',
    })
    if (code) {
      handleDetected(code.data)
      return
    }
  }

  animationFrameId = requestAnimationFrame(scanFrame)
}

function handleDetected(data: string) {
  close()
  const token = data.match(REPAIR_URL_PATTERN)?.[1]
  if (token) {
    void router.push(`/edit/${token}`)
    toast.success('Reparatur geöffnet')
  } else {
    toast.warning(`Kein Reparatur-QR-Code: ${data}`, 6000)
  }
}
</script>

<template>
  <ResponsiveDialog v-model="open" max-width="600px">
    <v-card>
      <v-card-title class="d-flex align-center">
        <v-icon icon="mdi-qrcode-scan" class="mr-2"></v-icon>
        <span>QR-Code scannen</span>
        <v-spacer></v-spacer>
        <v-btn icon="mdi-close" variant="text" aria-label="Schließen" @click="close"></v-btn>
      </v-card-title>
      <v-card-text>
        <div v-if="!camera.permissionDenied.value">
          <video
            ref="videoElement"
            class="app-media-preview qr-video bg-media-background rounded"
            autoplay
            playsinline
          ></video>
          <canvas ref="canvasElement" class="d-none"></canvas>
          <div v-if="scanning" class="text-center mt-3">
            <v-progress-circular indeterminate color="primary"></v-progress-circular>
            <p class="mt-2">Suche nach QR-Code …</p>
          </div>
        </div>
        <v-alert v-else type="error" class="mt-3">
          Kein Kamerazugriff. Bitte den Zugriff in den Browser-Einstellungen erlauben.
        </v-alert>
      </v-card-text>
      <v-card-actions>
        <v-spacer></v-spacer>
        <v-btn variant="text" @click="close">Abbrechen</v-btn>
      </v-card-actions>
    </v-card>
  </ResponsiveDialog>
</template>

<style scoped>
.qr-video {
  max-height: 400px;
}
</style>
