# Odoo Debrand

A simple Odoo module for replacing "Odoo" text mentions with "the system" in the user interface.

## Features

- **Text Replacement**: Automatically replaces "Odoo" with "the system" in on-screen text (excluding code blocks, scripts, and modal dialogs to avoid breaking functionality).

## Installation

1. Download or clone this repository.
2. Place the `odoo_debrand` folder in your Odoo addons directory.
3. Update your Odoo configuration to include the addons path if necessary.
4. Install the module through the Odoo Apps menu or using the command line:
   ```
   ./odoo-bin -c your_config.conf -d your_database -i odoo_debrand
   ```

## Usage

After installation, the module will automatically replace "Odoo" text with "the system" throughout the interface.

No additional configuration is required. The module works transparently in the background.

## Compatibility

- Tested on Odoo 18.0
- Compatible with Odoo Community and Enterprise editions
- Works with standard Odoo modules

## License

This module is licensed under LGPL-3. See the LICENSE file for details.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Author

**daniel geremew** - [daniellmim](https://github.com/daniellmim)

## Repository

[https://github.com/daniellmim/odoo_debrand](https://github.com/daniellmim/odoo_debrand)
