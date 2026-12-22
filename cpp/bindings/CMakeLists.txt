nanobind_add_module(_core NB_STATIC
  module.cpp
  schedule/bind_schedule.cpp
  schedule/schedule.cpp
  space/bind_field.cpp
  space/field.cpp
  space/field_bulk.cpp)
target_link_libraries(_core PRIVATE agent_harmony_headers)
target_compile_definitions(_core PRIVATE
  AGENT_HARMONY_VERSION="${PROJECT_VERSION}")
set_target_properties(_core PROPERTIES CXX_EXTENSIONS OFF)
install(TARGETS _core
  LIBRARY DESTINATION agent_harmony
  RUNTIME DESTINATION agent_harmony)

# Override nanobind's size optimization only for the scheduler hot loop.
set_property(SOURCE schedule/schedule.cpp APPEND PROPERTY COMPILE_OPTIONS
  "$<$<AND:$<CONFIG:Release>,$<CXX_COMPILER_ID:AppleClang,Clang,GNU>>:-O3>")

# nanobind's macOS symbol list omits the types used by the method fast path.
if(APPLE)
  target_link_options(_core PRIVATE "LINKER:-U,_PyMethod_Type" "LINKER:-U,_PyFunction_Type")
endif()
