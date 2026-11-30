// theme.cpp - Glass themes of the EU pages (dark / light)

#include "theme.h"
#include "pages.h"
#include "hw_display.h"
#include <cstring>

namespace nspanel_ha_blueprint {

    uint8_t home_theme = theme::DARK;
    uint16_t wifi_icon_color_sent = 0xFFFF;

    uint16_t theme_color(uint16_t color) {
        if (display_mode != 1) return color;  // Glass themes are EU only
        const uint8_t t = (home_theme == theme::LIGHT) ? theme::LIGHT : theme::DARK;
        if (color == 0) return theme::HIDDEN[t];
        if (t == theme::DARK) return color;

        uint16_t r = ((color >> 11) & 0x1F) * 255 / 31;
        uint16_t g = ((color >> 5) & 0x3F) * 255 / 63;
        uint16_t b = (color & 0x1F) * 255 / 31;
        const uint16_t mx = r > g ? (r > b ? r : b) : (g > b ? g : b);
        const uint16_t mn = r < g ? (r < b ? r : b) : (g < b ? g : b);

        if (mx - mn < 48) {  // Grey
            if (mx >= 150) return theme::TEXT[theme::LIGHT];
            if (mx >= 90) return theme::TEXT_MUTED_LIGHT;
            return color;
        }
        if (mx > 200) {  // Bright colour: darken so it reads on light glass
            r = r * 7 / 10;
            g = g * 7 / 10;
            b = b * 7 / 10;
        }
        return static_cast<uint16_t>(((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3));
    }

    bool theme_page(const char *page) {
        if (page == nullptr) return false;
        static const char *const THEMED[] = {"home", "notification", "qrcode", "settings", "utilities", "climate",
                                             "cover", "fan", "media_player", "confirm", "keyb_num",
                                             "calendar"};
        for (const char *name : THEMED) {
            if (strcmp(page, name) == 0) return true;
        }
        // buttonpage01-08, entitypage01-04, weather01-05
        return strncmp(page, "buttonpage", 10) == 0 || strncmp(page, "entitypage", 10) == 0 ||
               strncmp(page, "weather", 7) == 0;
    }

    bool theme_targets_themed(const char *target) {
        if (target == nullptr) return false;
        const char *dot = strchr(target, '.');
        if (dot != nullptr) {
            char page[16];
            const size_t len = static_cast<size_t>(dot - target);
            if (len >= sizeof(page)) return false;
            memcpy(page, target, len);
            page[len] = '\0';
            return theme_page(page);
        }
        return current_page_id < PAGE_COUNT && theme_page(page_names[current_page_id]);
    }

    uint8_t theme_weather_picture(int picture) {
        if (display_mode != 1 || picture < 1 || picture > theme::WEATHER_COUNT) return 0;
        const uint8_t t = (home_theme == theme::LIGHT) ? theme::LIGHT : theme::DARK;
        return theme::WEATHER_BASE[t] + picture - 1;
    }

    uint8_t theme_weather_page_picture(int picture) {
        if (display_mode != 1 || picture < 1 || picture > theme::WEATHER_COUNT) return 0;
        const uint8_t t = (home_theme == theme::LIGHT) ? theme::LIGHT : theme::DARK;
        return theme::WEATHER_PAGE_BASE[t] + picture - 1;
    }

    uint8_t theme_button_picture(bool on) {
        if (display_mode != 1) return theme::BUTTON_PICTURE_CLASSIC[on ? 1 : 0];
        const uint8_t t = (home_theme == theme::LIGHT) ? theme::LIGHT : theme::DARK;
        return theme::PAGE_PICTURE[t] + (on ? 2 : 1);
    }

}  // namespace nspanel_ha_blueprint
