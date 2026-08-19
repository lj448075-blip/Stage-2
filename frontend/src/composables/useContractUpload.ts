import { ref } from "vue";

/** 上传进度与速度管理的组合式函数 */
export function useContractUpload() {
  const uploadProgress = ref(0);
  const uploadSpeed = ref("0 B/s");
  const isUploading = ref(false);

  let _lastLoaded = 0;
  let _lastTime = 0;

  function _formatSpeed(bytesPerSecond: number): string {
    if (bytesPerSecond >= 1024 * 1024) {
      return `${(bytesPerSecond / 1024 / 1024).toFixed(1)} MB/s`;
    }
    if (bytesPerSecond >= 1024) {
      return `${(bytesPerSecond / 1024).toFixed(1)} KB/s`;
    }
    return `${bytesPerSecond.toFixed(0)} B/s`;
  }

  /** 上传进度回调，传递给 axios onUploadProgress */
  function handleProgress(progressEvent: { loaded: number; total?: number }) {
    if (progressEvent.total) {
      uploadProgress.value = Math.round(
        (progressEvent.loaded * 100) / progressEvent.total,
      );
    }

    const now = Date.now();
    if (_lastTime > 0 && now > _lastTime) {
      const deltaBytes = progressEvent.loaded - _lastLoaded;
      const deltaSec = (now - _lastTime) / 1000;
      if (deltaSec > 0) {
        uploadSpeed.value = _formatSpeed(deltaBytes / deltaSec);
      }
    }
    _lastLoaded = progressEvent.loaded;
    _lastTime = now;
  }

  function startUpload() {
    uploadProgress.value = 0;
    uploadSpeed.value = "0 B/s";
    isUploading.value = true;
    _lastLoaded = 0;
    _lastTime = 0;
  }

  function finishUpload() {
    uploadProgress.value = 100;
    isUploading.value = false;
  }

  function reset() {
    uploadProgress.value = 0;
    uploadSpeed.value = "0 B/s";
    isUploading.value = false;
    _lastLoaded = 0;
    _lastTime = 0;
  }

  return {
    uploadProgress,
    uploadSpeed,
    isUploading,
    handleProgress,
    startUpload,
    finishUpload,
    reset,
  };
}
