# FindMindVision.cmake
# --------------------
# Locates the official MindVision Camera SDK (C/C++ API) on Windows.
#
# Input (cache variable or environment variable):
#   MINDVISION_SDK_ROOT  SDK installation folder.
#                        Default: C:/Program Files (x86)/MindVision
#
# Layout verified against the installed "MindVision Camera SDK" on Windows:
#   <root>/Demo/VC++/Include/CameraApi.h        (+ CameraDefine.H, CameraStatus.h)
#   <root>/SDK/X64/MVCAMSDK_X64.lib + .dll      (64-bit)
#   <root>/SDK/MVCAMSDK.lib + .dll              (32-bit)
#   <root>/Demo/VC++/lib/MVCAMSDK[_X64].lib     (alternative import libraries)
#
# Output:
#   MindVision_FOUND, MINDVISION_INCLUDE_DIR, MINDVISION_LIBRARY,
#   MINDVISION_RUNTIME_DIR (folder holding the SDK DLL; must be on PATH at run time)
#   Imported target MindVision::SDK

if(NOT DEFINED MINDVISION_SDK_ROOT)
    if(DEFINED ENV{MINDVISION_SDK_ROOT})
        set(_mv_default "$ENV{MINDVISION_SDK_ROOT}")
    else()
        set(_mv_default "C:/Program Files (x86)/MindVision")
    endif()
    set(MINDVISION_SDK_ROOT "${_mv_default}" CACHE PATH "MindVision Camera SDK installation folder")
endif()
file(TO_CMAKE_PATH "${MINDVISION_SDK_ROOT}" MINDVISION_SDK_ROOT)

# The SDK library and the compiler must have the same bitness.
if(CMAKE_SIZEOF_VOID_P EQUAL 8)
    set(_mv_lib_name MVCAMSDK_X64)
    set(_mv_dll_name MVCAMSDK_X64.dll)
    set(_mv_lib_dirs "${MINDVISION_SDK_ROOT}/SDK/X64" "${MINDVISION_SDK_ROOT}/Demo/VC++/lib"
                     "${MINDVISION_SDK_ROOT}/lib/x64" "${MINDVISION_SDK_ROOT}/lib")
    set(_mv_dll_dirs "${MINDVISION_SDK_ROOT}/SDK/X64" "${MINDVISION_SDK_ROOT}/bin/x64"
                     "${MINDVISION_SDK_ROOT}/bin")
else()
    set(_mv_lib_name MVCAMSDK)
    set(_mv_dll_name MVCAMSDK.dll)
    set(_mv_lib_dirs "${MINDVISION_SDK_ROOT}/SDK" "${MINDVISION_SDK_ROOT}/Demo/VC++/lib"
                     "${MINDVISION_SDK_ROOT}/lib/x86" "${MINDVISION_SDK_ROOT}/lib")
    set(_mv_dll_dirs "${MINDVISION_SDK_ROOT}/SDK" "${MINDVISION_SDK_ROOT}/bin/x86"
                     "${MINDVISION_SDK_ROOT}/bin")
endif()

find_path(MINDVISION_INCLUDE_DIR
    NAMES CameraApi.h
    PATHS "${MINDVISION_SDK_ROOT}/Demo/VC++/Include"
          "${MINDVISION_SDK_ROOT}/Include"
          "${MINDVISION_SDK_ROOT}/include"
    NO_DEFAULT_PATH)

find_library(MINDVISION_LIBRARY
    NAMES ${_mv_lib_name}
    PATHS ${_mv_lib_dirs}
    NO_DEFAULT_PATH)

find_file(MINDVISION_DLL
    NAMES ${_mv_dll_name}
    PATHS ${_mv_dll_dirs}
    NO_DEFAULT_PATH)

include(FindPackageHandleStandardArgs)
find_package_handle_standard_args(MindVision
    REQUIRED_VARS MINDVISION_INCLUDE_DIR MINDVISION_LIBRARY
    REASON_FAILURE_MESSAGE
        "Set -DMINDVISION_SDK_ROOT=<folder> to the MindVision SDK installation (must contain CameraApi.h and ${_mv_lib_name}.lib). Current value: ${MINDVISION_SDK_ROOT}")

if(MindVision_FOUND)
    if(MINDVISION_DLL)
        get_filename_component(MINDVISION_RUNTIME_DIR "${MINDVISION_DLL}" DIRECTORY)
    else()
        set(MINDVISION_RUNTIME_DIR "")
        message(WARNING "${_mv_dll_name} not found under ${MINDVISION_SDK_ROOT}. "
                        "The program builds, but its folder must be on PATH to run.")
    endif()

    # UNKNOWN (not SHARED) on purpose: the vendor DLL must stay in its own
    # folder next to its plugins, so it is never copied by $<TARGET_RUNTIME_DLLS>.
    if(NOT TARGET MindVision::SDK)
        add_library(MindVision::SDK UNKNOWN IMPORTED)
        set_target_properties(MindVision::SDK PROPERTIES
            IMPORTED_LOCATION "${MINDVISION_LIBRARY}"
            INTERFACE_INCLUDE_DIRECTORIES "${MINDVISION_INCLUDE_DIR}")
    endif()

    message(STATUS "MindVision SDK headers : ${MINDVISION_INCLUDE_DIR}")
    message(STATUS "MindVision SDK library : ${MINDVISION_LIBRARY}")
    message(STATUS "MindVision SDK runtime : ${MINDVISION_RUNTIME_DIR}")
endif()

mark_as_advanced(MINDVISION_INCLUDE_DIR MINDVISION_LIBRARY MINDVISION_DLL)
