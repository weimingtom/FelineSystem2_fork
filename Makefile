#sudo apt update
#sudo apt install make gcc g++ gdb lftp
#sudo apt install libsdl2-dev libsdl2-mixer-dev libsdl2-ttf-dev

EMXX     := em++
CXX      := g++
EMPPFLAGS := -DASSETS=\"assets/\"

#added -fpermissive
CPPFLAGS := -DASSETS=\"build/apps/assets/\" -fpermissive -O0 -g3 

EMXXFLAGS := -sUSE_SDL=2 -sALLOW_MEMORY_GROWTH -sUSE_ZLIB=1 -sUSE_SDL_MIXER=1 -sUSE_SDL_TTF=2 -sFETCH -s'EXTRA_EXPORTED_RUNTIME_METHODS=["UTF8ToString"]' -sNO_DISABLE_EXCEPTION_CATCHING -fdeclspec --embed-file build/apps/assets/font.ttf@assets/font.ttf
CXXFLAGS := -w


uname_O := $(shell uname -o)
ifeq ($(uname_O),Msys)
LDFLAGS  := -LC:/x86_64-w64-mingw32/lib -lmingw32 -lSDL2main -lSDL2 -lSDL2_mixer -lSDL2_ttf -lz
else
LDFLAGS  := -LC:/x86_64-w64-mingw32/lib -lSDL2main -lSDL2 -lSDL2_mixer -lSDL2_ttf -lz
endif


BUILD    := ./build
OBJ_DIR  := $(BUILD)/objects
OBJ_DIR_LOCAL  := $(OBJ_DIR)/local
OBJ_DIR_WASM  := $(OBJ_DIR)/wasm
APP_DIR  := $(BUILD)/apps
TARGET_LOCAL   := a.exe
TARGET_WASM   := index.html
INCLUDE  := -Iinclude/ -Iinclude/asmodean/ -IC:/x86_64-w64-mingw32/include
SRC      :=                       \
   $(wildcard src/asmodean/*.cpp) \
   $(wildcard src/*.cpp)          \


OBJECTS_LOCAL  := $(SRC:%.cpp=$(OBJ_DIR_LOCAL)/%.o)
OBJECTS_WASM  := $(SRC:%.cpp=$(OBJ_DIR_WASM)/%.o)
# DEP = $(<:%.cpp=$(OBJ_DIR)/%.d)
DEP = $(patsubst %.o,%.d,$@)

DEPENDENCIES_LOCAL := $(OBJECTS_LOCAL:.o=.d)
DEPENDENCIES_WASM := $(OBJECTS_WASM:.o=.d)

#MKDIR = if not exist "$(@D)" mkdir "$(@D)"
MKDIR = mkdir -p "$(@D)"

#all: local wasm
all: local

wasm: $(APP_DIR)/$(TARGET_WASM)

local: $(APP_DIR)/$(TARGET_LOCAL)

$(OBJ_DIR_LOCAL)/%.o: %.cpp
	@$(MKDIR)
	$(CXX) -o $@ -c $< $(CXXFLAGS) $(INCLUDE) -MMD -MF $(DEP) $(CPPFLAGS)

$(OBJ_DIR_WASM)/%.o: %.cpp
	@$(MKDIR)
	$(EMXX) -o $@ -c $< $(EMXXFLAGS) $(CXXFLAGS) $(INCLUDE) -MMD -MF $(DEP) $(EMPPFLAGS)

$(APP_DIR)/$(TARGET_LOCAL): $(OBJECTS_LOCAL)
	@$(MKDIR)
	$(CXX) -o $@ $^ $(CXXFLAGS) $(LDFLAGS)

$(APP_DIR)/$(TARGET_WASM): $(OBJECTS_WASM)
	@$(MKDIR)
	$(EMXX) -o $@ $^ $(EMXXFLAGS) $(CXXFLAGS)

$(OBJ_DIR)/%.d:
	@$(MKDIR)

-include $(DEPENDENCIES_LOCAL)
-include $(DEPENDENCIES_WASM)

.PHONY: all

clean:
	rm -rf $(OBJ_DIR)
	rm -rf $(APP_DIR)/$(TARGET_LOCAL)

test:
	$(APP_DIR)/$(TARGET_LOCAL)

debug:
	gdb $(APP_DIR)/$(TARGET_LOCAL)


