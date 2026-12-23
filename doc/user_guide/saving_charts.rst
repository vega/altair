.. currentmodule:: altair

.. _user-guide-saving:

Saving Altair Charts
--------------------
Altair chart objects have a :meth:`Chart.save` method which allows charts
to be saved in a variety of formats. 

.. _saving-json:

JSON format
~~~~~~~~~~~
The fundamental chart representation output by Altair is a JSON string format;
one of the core methods provided by Altair is :meth:`Chart.to_json`, which
returns a JSON string that represents the chart content.
Additionally, you can save a chart to a JSON file using :meth:`Chart.save`,
by passing a filename with a ``.json`` extension.

For example, here we save a simple scatter-plot to JSON:

.. code-block:: python

    import altair as alt
    from altair.datasets import data

    chart = alt.Chart(data.cars.url).mark_point().encode(
        x='Horsepower:Q',
        y='Miles_per_Gallon:Q',
        color='Origin:N'
    )

    chart.save('chart.json')

The contents of the resulting file will look something like this:

.. code-block:: json

    {
      "$schema": "https://vega.github.io/schema/vega-lite/v6.json",
      "config": {
        "view": {
          "continuousHeight": 300,
          "continuousWidth": 300
        }
      },
      "data": {
        "url": "https://vega.github.io/vega-datasets/data/cars.json"
      },
      "encoding": {
        "color": {
          "field": "Origin",
          "type": "nominal"
        },
        "x": {
          "field": "Horsepower",
          "type": "quantitative"
        },
        "y": {
          "field": "Miles_per_Gallon",
          "type": "quantitative"
        }
      },
      "mark": {"type": "point"}
    }

This JSON can then be inserted into any web page using the vegaEmbed_ library.

.. _saving-html:

HTML format
~~~~~~~~~~~
If you wish for Altair to take care of the HTML embedding for you, you can
save a chart directly to an HTML file using

.. code-block:: python

    chart.save('chart.html')

This will create a simple HTML template page that loads Vega, Vega-Lite, and
vegaEmbed, such that when opened in a browser the chart will be rendered.

For example, here is a simplified version of the HTML generated for the
scatter plot above:

.. code-block:: HTML

    <!DOCTYPE html>
    <html>
    <head>
      <script src="https://cdn.jsdelivr.net/npm/vega@6"></script>
      <script src="https://cdn.jsdelivr.net/npm/vega-lite@6"></script>
      <script src="https://cdn.jsdelivr.net/npm/vega-embed@7"></script>
    </head>
    <body>
      <div id="vis"></div>
      <script type="text/javascript">
        var spec = {
          "$schema": "https://vega.github.io/schema/vega-lite/v6.json",
          "config": {
            "view": {
              "continuousHeight": 300,
              "continuousWidth": 300
            }
          },
          "data": {
            "url": "https://vega.github.io/vega-datasets/data/cars.json"
          },
          "encoding": {
            "color": {
              "field": "Origin",
              "type": "nominal"
            },
            "x": {
              "field": "Horsepower",
              "type": "quantitative"
            },
            "y": {
              "field": "Miles_per_Gallon",
              "type": "quantitative"
            }
          },
          "mark": {"type": "point"}
        };
        var opt = {"renderer": "canvas", "actions": false};
        vegaEmbed(document.currentScript.previousElementSibling, spec, opt);
      </script>
    </body>
    </html>

You can view the result here: `chart.html </_static/chart.html>`_.

By default, ``canvas`` is used for rendering the visualization in vegaEmbed. To 
change to ``svg`` rendering, use the ``embed_options`` as such:

.. code-block:: python

    chart.save('chart.html', embed_options={'renderer':'svg'})

If you need an HTML string object for further processing in custom HTML reports,
you can use the :meth:`Chart.to_html` method:

.. code-block:: python

    html_string = chart.to_html()
    # Use html_string in your custom HTML generation

The :meth:`Chart.to_html` method returns a string containing the HTML representation
of the chart, which can be embedded into larger HTML documents or processed
programmatically.


.. note::

   This is not the same as ``alt.renderers.enable('svg')``, what renders the 
   chart as a static ``svg`` image within a Jupyter notebook.


Embedding multiple charts on one page
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Use ``fullhtml=False`` with :meth:`Chart.to_html` to generate HTML fragments
that you can insert into the body of an existing page. Give each chart a
distinct ``output_div`` so your page's CSS and JavaScript can target each
chart by ID.

.. code-block:: python

    first_html = chart.properties(title="First chart").to_html(
        fullhtml=False, output_div="first-chart"
    )
    second_html = chart.properties(title="Second chart").to_html(
        fullhtml=False, output_div="second-chart"
    )

By default, the chart container has ``id="vis"``. The standard template renders
each chart in the div immediately before its script, even when the default ID
is repeated. If your HTML tooling moves a script away from its chart's div,
the template falls back to looking up the div by ID. Use distinct IDs in that
case to prevent the script from targeting the wrong chart container.


Offline HTML support
^^^^^^^^^^^^^^^^^^^^
By default, an HTML file generated by ``chart.save('chart.html')`` loads the necessary JavaScript dependencies from an online CDN location. This results in a small HTML file, but it means that an active internet connection is required in order to display the chart.

As an alternative, the ``inline=True`` keyword argument may be provided to ``chart.save`` to generate an HTML file that includes all necessary JavaScript dependencies inline. This results in a larger file size, but HTML files generated this way do not require an active internet connection to display.

.. code-block:: python

    chart.save('chart.html', inline=True)

.. note::

   Calling ``chart.save`` with ``inline=True`` requires :ref:`additional-dependencies`.

.. _html-dashboard:

Standalone dashboard as an HTML file
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

You can combine multiple charts and interactive controls into a standalone
HTML dashboard. The following example includes a search box, a dropdown,
a slider, and tooltips on hover. All of the data and JavaScript dependencies
are stored in the resulting file; sharing it does not require a Python
process or web server.

.. code-block:: python

    import altair as alt
    import pandas as pd

    source = pd.DataFrame({
        "Month": ["Jan", "Feb", "Mar", "Jan", "Feb", "Mar"],
        "Region": ["East", "East", "East", "West", "West", "West"],
        "Product": ["Alpha", "Beta", "Alpha", "Beta", "Alpha", "Beta"],
        "Sales": [120, 90, 150, 80, 130, 110],
    })

    region = alt.param(
        name="region_filter",
        value="All",
        bind=alt.binding_select(
            options=["All", "East", "West"], name="Region: "
        ),
    )
    search = alt.param(
        name="search_product",
        value="",
        bind=alt.binding(
            input="search", placeholder="Product", name="Search: "
        ),
    )
    minimum = alt.param(
        name="minimum_sales",
        value=0,
        bind=alt.binding_range(
            min=0, max=150, step=10, name="Minimum sales: "
        ),
    )

    filtered = (
        alt.Chart(source)
        .transform_filter(
            "region_filter == 'All' || datum.Region == region_filter"
        )
        .transform_filter(
            "indexof(lower(datum.Product), lower(search_product)) >= 0"
        )
        .transform_filter(alt.datum.Sales >= minimum)
    )

    totals = filtered.mark_bar().encode(
        x="Product:N",
        y="sum(Sales):Q",
        tooltip=["Product:N", "sum(Sales):Q"],
    )
    observations = filtered.mark_circle(size=100).encode(
        x="Month:O",
        y="Sales:Q",
        color="Region:N",
        tooltip=["Product:N", "Month:O", "Sales:Q"],
    )
    dashboard = (
        alt.hconcat(totals, observations)
        .add_params(region, search, minimum)
        .properties(title="Sales explorer")
    )

    dashboard.save("dashboard.html", inline=True)

Open ``dashboard.html`` in a modern browser to use the controls and hover
tooltips without the need to run a Python process. The example uses an in-memory
DataFrame so that the chart data is embedded in the HTML output, not loaded
from an external URL. You can view the generated offline example here:
`dashboard.html </_static/dashboard.html>`_.

.. note::

   Saving with ``inline=True`` requires :ref:`additional-dependencies` and
   produces a larger file than the default CDN-based HTML.

These controls filter data in the browser. If your dashboard needs live
database queries or Python callbacks, use a server-based dashboard framework
instead (see :ref:`display_dashboards`).

.. _saving-png:

PNG, SVG, and PDF format
~~~~~~~~~~~~~~~~~~~~~~~~
To save an Altair chart object as a PNG, SVG, or PDF image, you can use

.. code-block:: python

    chart.save('chart.png')
    chart.save('chart.svg')
    chart.save('chart.pdf')

.. note::

   :ref:`additional-dependencies` are required to save charts as images by running the javascript
   code necessary to interpret the Vega-Lite specification and output it in the form of an image.


altair_saver
^^^^^^^^^^^^

.. note::
   
   altair_saver was used in Altair 4 and earlier versions. It is no longer maintained and got superseded by vl-convert_ which provides a superior user experience and performance.


PNG Figure Size/Resolution
^^^^^^^^^^^^^^^^^^^^^^^^^^
When using ``chart.save()`` to create a PNG image, the resolution of the resulting image
defaults to 72 pixels per inch (ppi). To change the resolution of the image, while maintaining
the same physical size, the ``ppi`` argument may be provided to ``chart.save``. For example,
to save the image with a resolution of 200 pixels-per-inch::

    chart.save('chart.png', ppi=200)


To change the physical size of the resulting image while preserving the resolution, the
``scale_factor`` argument may be used. For example, to save the image at double the default
size at the default resolution of 72 ppi::

    chart.save('chart.png', scale_factor=2)

For SVG and PDF exports, set the chart's width and height before saving::

    chart.properties(width=600, height=400).save('chart.svg')

.. _additional-dependencies:

Additional Dependencies
~~~~~~~~~~~~~~~~~~~~~~~
Saving charts to images or offline HTML files requires the vl-convert_ package::

    conda install -c conda-forge vl-convert-python

or::

    pip install vl-convert-python

vl-convert_ does not require any external dependencies.
See the vl-convert documentation for information and for known
`limitations <https://github.com/vega/vl-convert#limitations>`_.

Sharable URL
~~~~~~~~~~~~
The :meth:`Chart.to_url` method can be used to build a sharable URL that opens the chart
specification in the online Vega editor_.

.. altair-plot::
    :output: repr

    import altair as alt
    from altair.datasets import data

    chart = alt.Chart(data.cars.url).mark_point().encode(
        x='Horsepower:Q',
        y='Miles_per_Gallon:Q',
        color='Origin:N'
    )

    chart.to_url()

.. _vl-convert: https://github.com/vega/vl-convert
.. _vegaEmbed: https://github.com/vega/vega-embed
.. _editor: https://vega.github.io/editor/
