// theme.h - Glass themes of the EU home page (dark / light)

#pragma once

#include <cstdint>
#include <string>

namespace nspanel_ha_blueprint {

    /**
     * The home page of the EU TFT has two glass themes. The TFT draws the background,
     * weather pictures and default text colour from the HMI global `swipex2`
     * (0 = dark, 1 = light); the firmware keeps the choice and adapts the colours that
     * the firmware and the blueprint send to home page components.
     */
    namespace theme {
        constexpr uint8_t DARK = 0;
        constexpr uint8_t LIGHT = 1;

        /// Status bar colour per theme. Home icons are "hidden" by painting them in this
        /// colour instead of black, as the glass background isn't black.
        constexpr uint16_t HIDDEN[2] = {4259, 63422};  // rgb(16,20,24), rgb(247,247,247): exact in RGB565

        /// Default text colour per theme.
        constexpr uint16_t TEXT[2] = {65535, 6438};  // white, rgb(29,36,51)

        /// Mid grey used in the light theme for mid-grey colours.
        constexpr uint16_t TEXT_MUTED_LIGHT = 23343;  // rgb(90,100,120)

        /// First themed weather picture (weather picture 1 = unknown).
        constexpr uint8_t WEATHER_BASE[2] = {52, 67};
        constexpr uint8_t WEATHER_COUNT = 15;
    }  // namespace theme

    extern uint8_t home_theme;              ///< Current theme (theme::DARK or theme::LIGHT)
    extern uint16_t wifi_icon_color_sent;   ///< Last colour sent to home.wifi_icon (0xFFFF = resend)

    /**
     * Adapts a colour meant for a home page component to the current theme.
     * Black becomes the status bar colour (hidden); in the light theme light
     * colours become dark and bright colours are darkened.
     */
    uint16_t theme_color(uint16_t color);

    /// True when `target` ("home.x", or "x" while home is the current page) is on the home page.
    bool theme_targets_home(const char *target);

    /// theme_color() for home page targets, the colour unchanged for others.
    inline uint16_t home_color(const char *target, uint16_t color) {
        return theme_targets_home(target) ? theme_color(color) : color;
    }

    /// theme_color() when `page` is "home", the colour unchanged for other pages.
    inline uint16_t page_color(const std::string &page, uint16_t color) {
        return page == "home" ? theme_color(color) : color;
    }

    /// Themed weather picture for a blueprint weather picture id (1-15), or 0 if out of range.
    uint8_t theme_weather_picture(int picture);

}  // namespace nspanel_ha_blueprint
