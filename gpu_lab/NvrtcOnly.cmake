# Minimal CUDA Driver + NVRTC installation (NVIDIA Python wheels are supported).
# No nvcc is needed: DrtEdgeMasks.cpp compiles the kernel at runtime.
find_path(DRT_CUDA_INCLUDE cuda.h REQUIRED)
find_path(DRT_NVRTC_INCLUDE nvrtc.h REQUIRED)
find_library(DRT_CUDA_DRIVER NAMES cuda REQUIRED)
find_library(DRT_NVRTC NAMES nvrtc libnvrtc.so.12 REQUIRED)
add_library(CUDA::cuda_driver SHARED IMPORTED)
set_target_properties(CUDA::cuda_driver PROPERTIES
  IMPORTED_LOCATION "${DRT_CUDA_DRIVER}"
  INTERFACE_INCLUDE_DIRECTORIES "${DRT_CUDA_INCLUDE}")
add_library(CUDA::nvrtc SHARED IMPORTED)
set_target_properties(CUDA::nvrtc PROPERTIES
  IMPORTED_LOCATION "${DRT_NVRTC}"
  INTERFACE_INCLUDE_DIRECTORIES "${DRT_NVRTC_INCLUDE}")
