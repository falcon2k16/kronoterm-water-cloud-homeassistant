# Kronoterm Water Cloud Integration for Home Assistant

## Introduction
The main purpose is to monitor the sensors on the Hot Water Heat Pump with the additional Cloud module from Kronoterm. This integration connects to the Kronoterm Water Cloud endpoints that have been discovered.

A shotout to [Favio25](https://github.com/Favio25/kronoterm-homeassistant) who made the original Kronoterm integration for Home Assistant, which served as a great starting point for this integration as the endpoints are similar.

## Overview
This custom integration provides support for Kronoterm hot water heat pumps with cloud module in Home Assistant. It fetches and displays various sensor data and operational statuses from the Kronoterm API, offering users valuable insights into their heat pump's temperatures and status.

Tested with:
- Kronoterm ECO WP2 with Water Cloud modules

## Features
- Integration with Kronoterm's API to fetch sensor and binary sensor data.
- Provides detailed information such as temperatures, modes, external source, and operational statuses.
- Configurable update intervals for data fetching.

#### To be added:
- As the device doesn't expose usage in kWh the running times of the compressor and electric heater haven't been implemented yet.
- Shifting through modes was not useful, so it has been left out for now.

## Installation

### Install via HACS
1. **Add the Repository**
   Open HACS in your Home Assistant interface and navigate to **Integrations**. Click the three dots in the top right corner and select **Custom Repositories**. Add this repository's URL and select **Integration** as the category.

2. **Install the Integration**
   After adding the repository, search for "Kronoterm Water Cloud Integration" in HACS under **Integrations**. Click on it and select **Install**.

3. **Restart Home Assistant**
   Restart Home Assistant to recognize the new integration.

4. **Add the Integration**
   Go to **Settings > Devices & Services** in Home Assistant. Click the "Add Integration" button and search for "Kronoterm Water Cloud Integration" Follow the prompts to configure the integration with your Kronoterm Water Cloud credentials.

### Manual Installation
1. **Download the Integration**
   Clone or download the repository containing this integration and place the folder in your Home Assistant `custom_components` directory. If the `custom_components` folder doesn't exist, create it in your Home Assistant configuration directory.

   ```
   <config_dir>/custom_components/kronoterm_water/
   ```

2. **Restart Home Assistant**
   Restart Home Assistant to recognize the new integration.

3. **Add the Integration**
   Go to **Settings > Devices & Services** in Home Assistant. Click the "Add Integration" button and search for "Kronoterm Water Cloud Integration" Follow the prompts to configure the integration with your Kronoterm credentials.

4. **Customize Update Intervals** (Optional)
   Update intervals can be modified by specifying the `scan_interval` parameter in the configuration.

## Troubleshooting
- **Integration Not Showing**: Ensure the integration is placed in the correct directory and Home Assistant is restarted.
- **Data Fetch Errors**: Check your internet connection and verify your Kronoterm credentials in the configuration.
- **API Limitations**: If data isn't refreshing as expected, verify the update intervals and API connectivity.

## Contribution
Contributions are welcome! Submit pull requests or open issues for bugs, enhancements, or feature requests.

---
