// theme.h - Glass themes of the EU pages (dark / light)

#pragma once

#include <cstdint>
#include <string>

namespace nspanel_ha_blueprint {

    /**
     * The home page and most other pages of the EU TFT have two glass themes. The TFT
     * draws the backgrounds, pictures and default text colours from the HMI global
     * `swipex2` (0 = dark, 1 = light); the firmware keeps the choice and adapts the
     * colours that the firmware and the blueprint send to the themed pages
     * (see theme_page() and hmi/dev/ui/eu/glass/pages.py).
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

        /// First themed weather picture (weather picture 1 = unknown): home (40x40), weather pages (100x100).
        constexpr uint8_t WEATHER_BASE[2] = {52, 67};
        constexpr uint8_t WEATHER_PAGE_BASE[2] = {91, 106};
        constexpr uint8_t WEATHER_COUNT = 15;

        /// Page background picture per theme; +1 = button tiles off, +2 = button tiles on.
        constexpr uint8_t PAGE_PICTURE[2] = {85, 88};
        /// Button page pictures of the original design (off, on).
        constexpr uint8_t BUTTON_PICTURE_CLASSIC[2] = {46, 47};
    }  // namespace theme

    extern uint8_t home_theme;              ///< Current theme (theme::DARK or theme::LIGHT)
    extern uint16_t wifi_icon_color_sent;   ///< Last colour sent to home.wifi_icon (0xFFFF = resend)

    /**
     * Adapts a colour meant for a component of a themed page to the current theme.
     * Black becomes the status bar colour (hidden); in the light theme light
     * colours become dark and bright colours are darkened.
     */
    uint16_t theme_color(uint16_t color);

    /// True for the pages with glass themes (home, button, entity and weather pages, ...).
    bool theme_page(const char *page);

    /// True when `target` ("page.x", or "x" on the current page) is on a themed page.
    bool theme_targets_themed(const char *target);

    /// theme_color() for targets on themed pages, the colour unchanged for others.
    inline uint16_t glass_color(const char *target, uint16_t color) {
        return theme_targets_themed(target) ? theme_color(color) : color;
    }

    /// theme_color() when `page` is a themed page, the colour unchanged for other pages.
    inline uint16_t page_color(const char *page, uint16_t color) {
        return theme_page(page) ? theme_color(color) : color;
    }
    inline uint16_t page_color(const std::string &page, uint16_t color) { return page_color(page.c_str(), color); }

    /// Themed weather picture for a blueprint weather picture id (1-15), or 0 if out of range.
    uint8_t theme_weather_picture(int picture);

    /// Themed 100x100 picture for the weather pages, or 0 if out of range.
    uint8_t theme_weather_page_picture(int picture);

    /// Picture behind a button of the button pages (glass tiles on the EU TFT).
    uint8_t theme_button_picture(bool on);

}  // namespace nspanel_ha_blueprint
