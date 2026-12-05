export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} kB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function isImage(contentType: string): boolean {
  return contentType.startsWith('image/')
}

export function fileIcon(contentType: string): string {
  if (isImage(contentType)) return 'mdi-image'
  if (contentType === 'application/pdf') return 'mdi-file-pdf-box'
  return 'mdi-file-outline'
}

export function dataUrlToFile(dataUrl: string, filename: string): File {
  const [header = '', data = ''] = dataUrl.split(',')
  const mime = header.match(/:(.*?);/)?.[1] || 'image/jpeg'
  const bytes = atob(data)
  const arr = new Uint8Array(bytes.length)
  for (let i = 0; i < bytes.length; i++) arr[i] = bytes.charCodeAt(i)
  return new File([arr], filename, { type: mime })
}

export const PORTRAIT_CAMERA_CONSTRAINTS: MediaStreamConstraints = {
  video: {
    facingMode: { ideal: 'environment' },
    aspectRatio: { ideal: 3 / 4 },
    width: { ideal: 1080 },
    height: { ideal: 1440 },
  },
  audio: false,
}

export function portraitCropRect(sourceWidth: number, sourceHeight: number) {
  const aspectRatio = 3 / 4
  const sourceAspectRatio = sourceWidth / sourceHeight
  const width = sourceAspectRatio > aspectRatio ? sourceHeight * aspectRatio : sourceWidth
  const height = sourceAspectRatio > aspectRatio ? sourceHeight : sourceWidth / aspectRatio

  return {
    x: (sourceWidth - width) / 2,
    y: (sourceHeight - height) / 2,
    width,
    height,
  }
}

export function capturePortraitPhoto(
  video: HTMLVideoElement,
  filename: string,
  quality = 0.85
): File | null {
  const sourceWidth = video.videoWidth
  const sourceHeight = video.videoHeight
  if (!sourceWidth || !sourceHeight) return null

  const crop = portraitCropRect(sourceWidth, sourceHeight)

  const canvas = document.createElement('canvas')
  canvas.width = Math.round(crop.width)
  canvas.height = Math.round(crop.height)
  const context = canvas.getContext('2d')
  if (!context) return null

  context.drawImage(
    video,
    crop.x,
    crop.y,
    crop.width,
    crop.height,
    0,
    0,
    canvas.width,
    canvas.height
  )
  return dataUrlToFile(canvas.toDataURL('image/jpeg', quality), filename)
}

/** Let the browser save a Blob (e.g. a generated PDF) under the given file name. */
export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}
