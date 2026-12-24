#ifndef PSO_UI_WINDOW_TWINDOWSUBQUESTBOARD_H
#define PSO_UI_WINDOW_TWINDOWSUBQUESTBOARD_H

#include "types.h"
#include "pso/system/task/TObject.h"

class TQuestThreadBoard;
struct TWindowMainMenu;
struct TWindowSubQuestBoardSelect;

struct TWindowSubQuestBoard : public TObject {
    // The states of run_task.
    enum state_id {
        STATE_INIT = 0,
        STATE_OPEN_SELECT = 1,
        STATE_SELECT = 2,
        STATE_OPEN_THREAD_BOARD = 3,
        STATE_THREAD_BOARD = 4,
        STATE_CLOSED = 5,
    };

    TWindowSubQuestBoard(TObject *object, s32 client);
    virtual ~TWindowSubQuestBoard();
    u8 state;
    u8 pad_1d[0x3];
    s32 client;
    TWindowMainMenu *parent_menu;
    TWindowSubQuestBoardSelect *select_window;
    TQuestThreadBoard *quest_thread_board;

    static const char *class_name;
    virtual void render();
    virtual void run_task();
};

LAYOUT_ASSERT(TWindowSubQuestBoard_size, sizeof(TWindowSubQuestBoard) == 0x30);

// The option setters TWindowSubOption::apply_option_value calls, one per GAME_OPTION_*: each stores
// value into one bit field of client_id's CharacterSaveRecord::card_window_flags.
void set_auto_disconnect_option(s32 client_id, s32 value);
void set_message_speed_option(s32 client_id, s32 value);
void set_rumble_option(s32 client_id, s32 value);
void set_cursor_position_option(s32 client_id, s32 value);
void set_button_config_option(s32 client_id, s32 value);
void set_map_direction_option(s32 client_id, s32 value);

// C-stick camera mod: how fast the C stick turns the camera. The value is the option's row
// index, so the order here is also the menu order.
enum camera_sensitivity_id {
    CAMERA_SENSITIVITY_LOW = 0,
    CAMERA_SENSITIVITY_NORMAL = 1,
    CAMERA_SENSITIVITY_HIGH = 2,
    CAMERA_SENSITIVITY_VERY_HIGH = 3,
};

// C-stick camera mod: the camera sensitivity option (GAME_OPTION_CAMERA_SENSITIVITY), one of
// camera_sensitivity_id, held in bits 19-20 of card_window_flags. Zero (the vanilla default for
// those bits) reads as the slowest level, so an untouched save still turns, just gently.
void set_camera_sensitivity_option(s32 client_id, s32 value);
s32 get_camera_sensitivity_option(s32 client_id);

#endif
