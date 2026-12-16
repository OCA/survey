/** @odoo-module **/
/* global FileReader */
import publicWidget from "@web/legacy/js/public/public_widget";

publicWidget.registry.SurveyFormWidget.include({
    /**
     * Read the selected files before delegating to the standard submit
     * flow, so that validation, session handling and navigation stay those
     * of the survey module.
     */
    _submitForm(options) {
        // This._super is only bound during the synchronous call, while the
        // selected files are read asynchronously: keep a reference to it.
        const superSubmit = this._super.bind(this);
        return this._getSubmitBinaryValues().then((values) => {
            this._binaryValues = values;
            return superSubmit(options);
        });
    },

    _prepareSubmitValues(formData, params) {
        const result = this._super(formData, params);
        Object.assign(params, this._binaryValues || {});
        return result;
    },

    /**
     * @returns {Promise<Object>} the selected files, by question id, encoded
     *   as expected by the server (base64 without the data URL prefix).
     */
    async _getSubmitBinaryValues() {
        const values = {};
        const inputs = this.el.querySelectorAll(
            "input[type=file][data-question-type='binary'], " +
                "input[type=file][data-question-type='multi_binary']"
        );
        await Promise.all(
            Array.from(inputs, (input) => this._addSubmitBinaryValues(values, input))
        );
        return values;
    },

    async _addSubmitBinaryValues(values, input) {
        if (!input.files.length) {
            return;
        }
        values[input.name] = await Promise.all(
            Array.from(input.files, async (file) => ({
                data: (await this._readFileAsDataURL(file)).split(",")[1],
                filename: file.name,
                size: file.size,
                type: file.type,
            }))
        );
    },

    _readFileAsDataURL(file) {
        return new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = (event) => resolve(event.target.result);
            reader.onerror = reject;
            reader.readAsDataURL(file);
        });
    },
});
